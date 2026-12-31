# Modified PI0.5 sampler split into prefix and denoising stages.
# Copyright 2025 Physical Intelligence and The HuggingFace Inc. team.
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import torch

from lerobot.policies.common.vla_utils import make_att_2d_masks, prepare_attention_masks_4d
from lerobot.policies.common.flow_matching import euler_integrate
from lerobot.policies.pi05.modeling_pi05 import _prepare_trained_rtc_prefix


@dataclass(frozen=True)
class PrefixCache:
    """One-shot prefix cache. Transfer to exactly one decoder after producer completion."""

    past_key_values: Any
    prefix_pad_masks: torch.Tensor
    owner_model_id: int
    prefix_tokens: int


@torch.no_grad()
def build_prefix_cache(model, images, img_masks, tokens, masks, states=None, state_masks=None):
    """Copy exactly the prefix stage in PI05Pytorch.sample_actions()."""
    if model.training:
        raise RuntimeError("C-2A split sampler requires model.eval()")
    prefix_embs, prefix_pad_masks, prefix_att_masks = model.embed_prefix(
        images, img_masks, tokens, masks, states, state_masks
    )
    prefix_att_2d_masks = make_att_2d_masks(prefix_pad_masks, prefix_att_masks)
    prefix_position_ids = torch.cumsum(prefix_pad_masks, dim=1) - 1
    prefix_att_2d_masks_4d = prepare_attention_masks_4d(prefix_att_2d_masks)
    model.paligemma_with_expert.paligemma.model.language_model.config._attn_implementation = "eager"
    _, past_key_values = model.paligemma_with_expert.forward(
        attention_mask=prefix_att_2d_masks_4d,
        position_ids=prefix_position_ids,
        past_key_values=None,
        inputs_embeds=[prefix_embs, None],
        use_cache=True,
    )
    return PrefixCache(
        past_key_values=past_key_values,
        prefix_pad_masks=prefix_pad_masks,
        owner_model_id=id(model),
        prefix_tokens=int(prefix_pad_masks.shape[1]),
    )


@torch.no_grad()
def sample_actions_from_prefix(model, cache, noise, num_steps=None, **kwargs):
    """Copy AE + Guided RTC stage in PI05Pytorch.sample_actions()."""
    if cache.owner_model_id != id(model):
        raise ValueError("PrefixCache belongs to a different PI05 model instance")
    if model.training:
        raise RuntimeError("C-2A split sampler requires model.eval()")
    if num_steps is None:
        num_steps = model.config.num_inference_steps
    if noise.ndim != 3 or noise.shape[0] != cache.prefix_pad_masks.shape[0]:
        raise ValueError("Noise shape/batch does not match prefix cache")

    rtc_mode = "guided"
    trained_prefix = trained_prefix_mask = None
    if model._rtc_enabled():
        rtc_mode = model.rtc_processor.rtc_config.mode
        if rtc_mode == "trained":
            training_max_delay = int(getattr(model.config, "rtc_training_max_delay", 0))
            if training_max_delay <= 0:
                raise ValueError(
                    "RTC mode='trained' requires a checkpoint trained with "
                    "policy.rtc_training_max_delay > 0."
                )
            trained_prefix, trained_prefix_mask = _prepare_trained_rtc_prefix(
                noise,
                kwargs.get("prev_chunk_left_over"),
                int(kwargs.get("inference_delay") or 0),
                training_max_delay,
            )

    return euler_integrate(
        lambda input_x_t, current_timestep: model.denoise_step(
            prefix_pad_masks=cache.prefix_pad_masks,
            past_key_values=cache.past_key_values,
            x_t=input_x_t,
            timestep=current_timestep,
        ),
        noise,
        num_steps,
        rtc_processor=model.rtc_processor,
        rtc_enabled=model._rtc_enabled() and rtc_mode == "guided",
        inference_delay=kwargs.get("inference_delay"),
        prev_chunk_left_over=kwargs.get("prev_chunk_left_over"),
        execution_horizon=kwargs.get("execution_horizon"),
        hard_prefix=trained_prefix,
        hard_prefix_mask=trained_prefix_mask,
    )
