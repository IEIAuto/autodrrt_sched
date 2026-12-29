"""PI0.5 LIBERO adapter. Frozen parameters, independent module state."""
import copy
import hashlib
from pathlib import Path

SHA = '5746164601a3d5b958f8a88b75e8d9c6df6b3485a623246f07a024fea9fa2773'


def inspect_env():
    import torch
    import lerobot.policies.pi05.modeling_pi05 as module
    from . import split
    digest = hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()
    print("torch", torch.__version__, "CUDA", torch.version.cuda, "PI05", digest)
    if digest != SHA:
        raise RuntimeError("Expected LeRobot 4aaff99 modeling_pi05.py, see README")
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable")
    print(torch.cuda.get_device_name(), "free/total bytes", torch.cuda.mem_get_info())


class Libero:
    size = 50

    def __init__(self, path, horizon, rtc, parallel, verify):
        inspect_env()
        import torch
        from lerobot.configs import PreTrainedConfig
        from lerobot.configs.types import RTCAttentionSchedule
        from lerobot.policies.pi05 import PI05Policy
        from lerobot.policies.factory import make_pre_post_processors
        from lerobot.policies.rtc.configuration_rtc import RTCConfig
        path = str(Path(path).resolve(strict=True))
        cfg = PreTrainedConfig.from_pretrained(path, local_files_only=True)
        cfg.device = 'cuda'
        cfg.compile_model = cfg.gradient_checkpointing = False
        cfg.rtc_config = RTCConfig(enabled=rtc, mode='guided', execution_horizon=horizon,
                                   max_guidance_weight=5., debug=False,
                                   prefix_attention_schedule=RTCAttentionSchedule.EXP)
        if (cfg.chunk_size != 50 or cfg.output_features['action'].shape[0] != 7
                or cfg.use_visual_memory or cfg.use_proprioceptive_memory):
            raise ValueError("expected memory-free LIBERO 50x7")
        self.policy = PI05Policy.from_pretrained(path, config=cfg, strict=True,
                                                 local_files_only=True).eval()
        self.pre, self.post = make_pre_post_processors(
            self.policy.config, path,
            preprocessor_overrides={'device_processor': {'device': 'cuda'}})
        if any(type(s).__name__ == 'RelativeActionsProcessorStep' and
               getattr(s, 'enabled', False) for s in self.pre.steps):
            raise ValueError("relative actions need re-anchoring")
        model = self.policy.model.requires_grad_(False)
        if model._rtc_enabled() != rtc:
            raise RuntimeError("RTC initialization mismatch")
        # One parameter allocation. Never mutate or reload weights in an episode.
        self.encoder = (copy.deepcopy(model, {id(p): p for p in model.parameters()})
                        if parallel else model)
        self.v = torch.cuda.Stream()
        self.a = torch.cuda.Stream(priority=-1) if parallel else self.v
        self.rtc, self.verify = rtc, verify
        torch.cuda.synchronize()

    def encode(self, key, obs):
        import torch
        from lerobot.utils.constants import OBS_LANGUAGE_TOKENS, OBS_LANGUAGE_ATTENTION_MASK
        from .split import build_prefix_cache
        with torch.cuda.stream(self.v), torch.no_grad():
            def image(name):
                return torch.tensor(obs[name], dtype=torch.float32).permute(2, 0, 1).contiguous()/255
            batch = self.pre({'observation.images.image': image('image'),
                              'observation.images.image2': image('wrist'),
                              'observation.state': torch.tensor(obs['state'], dtype=torch.float32),
                              'task': obs['prompt']})
            images, masks = self.policy._preprocess_images(batch)
            cache = build_prefix_cache(self.encoder, images, masks, batch[OBS_LANGUAGE_TOKENS],
                                       batch[OBS_LANGUAGE_ATTENTION_MASK])
            self.v.synchronize()
            return key, cache, batch

    def decode(self, key, token, old, delay, horizon):
        import torch
        from dataclasses import replace
        from .split import sample_actions_from_prefix
        source, cache, batch = token
        if source != key or cache.owner_model_id != id(self.encoder):
            raise RuntimeError("invalid prefix owner or tick")
        model = self.policy.model
        with torch.cuda.stream(self.a), torch.no_grad():
            noise = torch.randn((1, 50, model.config.max_action_dim), device='cuda',
                                generator=torch.Generator(device='cuda').manual_seed(42+key))
            kw = {}
            if old and self.rtc:
                kw.update(prev_chunk_left_over=torch.stack(old).cuda().unsqueeze(0),
                          inference_delay=delay, execution_horizon=horizon)
            raw = sample_actions_from_prefix(model, replace(cache, owner_model_id=id(model)),
                                             noise.clone(), **kw)[:, :, :7]
            if self.verify:
                reference = self.policy.predict_action_chunk(batch, noise=noise, **kw)
                torch.testing.assert_close(raw, reference, atol=1e-4, rtol=1e-4)
            out = self.post(raw.clone())
            for x in (raw, out):
                if tuple(x.shape) != (1, 50, 7) or not torch.isfinite(x).all():
                    raise ValueError("invalid actions")
            result = raw[0].detach().cpu(), out[0].detach().float().cpu()
            self.a.synchronize()
            return result
