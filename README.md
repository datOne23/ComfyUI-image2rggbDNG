# comfyui-rggb-dng

ComfyUI custom nodes to merge bracketed exposures into a single-channel Bayer (RGGB/GRBG/GBRG/BGGR) mosaic and save it as a true CFA DNG.

## Nodes

- **RGGB Merge To Mosaic** (`image/rggb`) — fuses 3–5 bracketed `IMAGE` tensors into a single-channel Bayer mosaic.
- **RGGB Save DNG** (`image/rggb`) — writes the mosaic as a true CFA DNG (PhotometricInterpretation 32803) via `tifffile`.

## Install

### ComfyUI Manager
Install from the Manager UI by searching for `comfyui-rggb-dng`, or place this directory in `ComfyUI/custom_nodes/comfyui-rggb-dng/` and restart.

Dependencies (`numpy`, `tifffile`) are installed automatically from `requirements.txt`.

### Manual
```bash
cd ComfyUI/custom_nodes
git clone https://github.com/<user>/comfyui-rggb-dng
pip install -r comfyui-rggb-dng/requirements.txt
```

## Usage

1. Load bracketed exposures with `Load Image` (baseline, under_1, over_1 required; under_2, over_2 optional).
2. Connect them to **RGGB Merge To Mosaic**. Pick the Bayer `pattern`, `bit_depth`, and `fusion_method`.
3. Connect the `mosaic` output to **RGGB Save DNG**. Set filename/camera metadata and compression.
4. The DNG is written to the ComfyUI output directory.

## Inputs / outputs

### RGGB Merge To Mosaic
- Inputs: `baseline`, `under_1`, `over_1` (required), `under_2`, `over_2` (optional), `pattern`, `bit_depth`, `fusion_method`, `linear_hint`.
- Outputs: `mosaic` (`RGGB_MOSAIC`), `preview` (`IMAGE`, quick demosaiced preview).

### RGGB Save DNG
- Inputs: `mosaic` (`RGGB_MOSAIC`), `filename_prefix`, `unique_camera_model`, `make`, `model`, `compression`, `save_metadata`.
- Output: saves a `.dng` file (output node).

## Technical notes

- **True CFA DNG, not Linear DNG.** PhotometricInterpretation is 32803 with `CFARepeatPatternDim`, `CFAPattern`, DNG version tags, black/white levels, identity `ColorMatrix1`, and `AsShotNeutral`.
- **8-bit source ceiling (known limitation).** ComfyUI `LoadImage` converts images via PIL and returns float32 in [0,1] from 8-bit data (`np.array(...)/255.0`). A 16-bit PNG source is truncated to 8-bit on load, so fusion cannot recover clipped highlight/shadow information. This node does not change that behavior.
- **Fusion.** `mertens_lite` uses per-pixel contrast/saturation/well-exposedness weights (normalized) over the bracket stack. `weighted_avg` is a simple mean. `linear_hint` optionally applies an approximate sRGB-to-linear lift (`^2.2`, engineering judgment) before fusion.
- **Compression.** `zlib`/`zip` use Python's built-in deflate (no extra deps). `lzw` requires `imagecodecs` to be installed; if missing the node falls back to `zlib` with a warning.
- **Not sensor-authentic.** The DNG is RAW-like/editable with synthetic camera metadata, not data from a real sensor.

## Dependencies

- `numpy`
- `tifffile`

## License

MIT
