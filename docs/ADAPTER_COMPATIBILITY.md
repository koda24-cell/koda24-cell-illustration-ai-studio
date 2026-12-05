# Adapter compatibility
The normal Diffusers LoRA/LoCon route is unchanged. LoKr and LoHa common full/factorized forms use local verified safetensors and strictly mapped SDXL weights; unsupported variants (including unhandled Tucker/DoRA fields) stop rather than silently skip. No model file is modified. The runtime cache key includes adapter IDs and strength to avoid applying a merged weight twice or leaking it across configurations.

A homogeneous adapter batch runs a load-only preflight before parallel generation. Mixed jobs retain independent runtime checks. Use python -m studio adapter-preflight JOB for manual checks after models-verify. A passing load-only test is not proof of image quality. Real-model validation is pending. No safety scan bypass, new model or new dependency is introduced.

Reference: https://huggingface.co/docs/diffusers/main/using-diffusers/loading_adapters ; https://github.com/KohakuBlueleaf/LyCORIS/blob/main/lycoris/modules/lokr.py

## Follow-up to run 47359657802
852/876 groups mapped; 24 CLIP-L MLP groups rejected. Exact factor dimensions and rejected target reason now appear in ADAPTER_MAPPING_DETAIL. Added documented Tucker reconstruction and explicit singleton 1x1 spatial handling; this is not evidence that the remaining 24 are fixed. Arbitrary transposition, padding and partial load are prohibited. Full real model preflight required.

## Follow-up to run 47510368483
The real CLIP-L inventory showed unwrapped `encoder.layers.N.mlp.fc1/fc2` paths while the adapter keys include `text_model`. Observed factor shapes (6,6) x (512,128) and (6,6) x (128,512) produce the exact target dimensions (3072,768) and (768,3072). Support the optional wrapper prefix only for the explicit MLP aliases. Keep encoder isolation, exact target shape checks and all-or-nothing mapping. Added regression coverage of all 24 layer/MLP combinations. New real-model preflight and image generation remain pending.
