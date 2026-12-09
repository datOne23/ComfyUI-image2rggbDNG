# comfyui-rggb-dng — Build Specification & Research Dossier

**Pack:** `comfyui-rggb-dng` (two ComfyUI custom nodes)
**Author:** Kilo (technical planning agent)
**Status:** Implementation-ready plan (no source code written)
**Plan file:** `.kilo/plans/1796803327823-comfyui-rggb-dng-plan.md`

---

## 1. Executive summary

**Recommended dependency stack:**
- `numpy` (bundled with ComfyUI; declared in `requirements.txt` for Manager installs)
- `tifffile` (Pypi, BSD-3-Clause) — single external dependency; writes TIFF + arbitrary DNG tags via `imwrite(..., extratags=[...])`
- `imagecodecs` — **optional**, only required if the user chooses `lzw` compression (zlib/deflate use Python's built-in `zlib`)

**Chosen DNG-writing path:** `tifffile.imwrite` with `photometric='CFA'` + `extratags` carrying the full DNG tag set, re-opened and re-validated with `tifffile.TiffFile`. No SDK, no CLI shell-out, no rawpy.

**Most likely-to-fail step:** Getting the DNG tag set exactly right so the file is recognized as a true CFA DNG (not a Linear DNG). In particular the `CFAPattern` tag ID (0x828E per DNG spec) vs ExifTool's `CFAPattern2`/`CFAPattern` labeling discrepancy must be resolved during implementation, and the `CFARepeatPatternDim`/`CFAPattern` values must match the chosen Bayer pattern exactly. Mitigation: the smoke test re-opens the saved file and asserts `tags['CFAPattern'].value` and `PhotometricInterpretation == 32803`.

---

## 2. Research dossier

| URL | Finding | Decision informed |
|-----|---------|-------------------|
| https://docs.comfy.org/custom-nodes/backend/server_overview | V1 node schema: `INPUT_TYPES` (classmethod, `required`/`optional`/`hidden` keys), `RETURN_TYPES`, `RETURN_NAMES`, `FUNCTION`, `CATEGORY`, `OUTPUT_NODE`, `IS_CHANGED`, `VALIDATE_INPUTS`. Optional inputs are passed only if connected; provide defaults or `**kwargs`; disconnected optional → use `None` sentinel. | Node class skeleton, optional image handling (`under_2`/`over_2` arrive as `None` when unconnected). |
| https://docs.comfy.org/custom-nodes/backend/images_and_masks | `IMAGE` = `torch.Tensor`, shape `[B,H,W,C]`, `C=3`, float32, range [0,1]. | Confirms input contract for all 5 bracket sockets. |
| https://docs.comfy.org/custom-nodes/backend/datatypes | Custom datatype = unique UPPERCASE string; usable in `INPUT_TYPES`/`RETURN_TYPES`; must add `{"forceInput": True}` so the client treats it as an input socket, not a widget. | `RGGB_MOSAIC` custom socket type design. |
| https://docs.comfy.org/custom-nodes/backend/more_on_inputs.md | Hidden inputs: `UNIQUE_ID`, `PROMPT`, `EXTRA_PNGINFO`. `IS_CHANGED` compared by inequality; return `float("NaN")` to force always-changed. | Save node hidden inputs for metadata; passthrough result. |
| https://github.com/Comfy-Org/ComfyUI/blob/master/nodes.py (raw, saved tool output) | `SaveImage` (line 1669): `INPUT_TYPES` required `images` (IMAGE), `filename_prefix` (STRING default `"ComfyUI"`, supports `%date:yyyy-MM-dd%` tokens); hidden `prompt`/`extra_pnginfo`; `RETURN_TYPES=("IMAGE",)`, `RETURN_NAMES=("images",)`, `OUTPUT_NODE=True`, `CATEGORY="image"`. `save_images` returns `{"ui": {"images": results}, "result": (images,)}` where each result = `{"filename","subfolder","type"}`. Uses `folder_paths.get_save_image_path(filename_prefix, output_dir, width, height)` → `(full_output_folder, filename, counter, subfolder, filename_prefix)`. | Mirror `SaveImage` UX contract exactly for `RGGBSaveDNG` (filename_prefix tokens, output dir, `ui`+`result` return, `OUTPUT_NODE=True`). |
| https://github.com/Comfy-Org/ComfyUI/blob/master/nodes.py (raw) | `LoadImage` (line 1747): `image = np.array(image).astype(np.float32) / 255.0` after `convert("RGB")`. | **Confirmed 8-bit ceiling:** LoadImage truncates 16-bit PNG to 8-bit via PIL→numpy→/255. Stated as README limitation. |
| https://docs.comfy.org/registry/specifications | `pyproject.toml` `[project]`: `name` (required, <100 chars, no leading digit/special, avoid "ComfyUI" prefix), `version` (semver X.Y.Z), `license`, `description`, `[project.urls] Repository`, `requires-python`, `dependencies`. `[tool.comfy]`: `PublisherId` (required), `DisplayName`, `Icon`, `Banner`, `requires-comfyui`, `includes`. | `pyproject.toml` skeleton (section 6). |
| https://github.com/ltdrdata/ComfyUI-Manager | Manager installs custom node packs from `custom_nodes/<pack>/`; subdirectory name = normalized `name` from `pyproject.toml`. Special files auto-handled: `pyproject.toml`, `requirements.txt` (pip-installed on install), `install.py`. Clean uninstall = delete the pack directory. No symlink hacks needed. | Manager-compatible layout confirmed; `requirements.txt` + `pyproject.toml` both required. |
| https://github.com/cubiq/ComfyUI_essentials | Real clean pack layout: `__init__.py`, `image.py`/per-domain modules, `pyproject.toml`, `requirements.txt`, `LICENSE`, `README.md`. Minimal `pyproject.toml` = `[project] name/version/description/license/dependencies`, `[project.urls] Repository`, `[tool.comfy] PublisherId/DisplayName/Icon`. | Repo tree (section 5) and pyproject model. |
| https://github.com/cgohlke/tifffile + https://www.cgohlke.com/docs/tifffile/ | `imwrite(file, data, *, ..., photometric=..., extratags=Sequence[TagTuple], compression=..., ...)` and `TiffWriter.write(data, ..., extratags=..., ...)`. `TagTuple = (code:int, dtype:DATATYPE, count:int, value:Sequence[Any], writeonce:bool)`. `photometric='CFA'` writes PhotometricInterpretation=32803 and explicitly requires `CFARepeatPatternDim`/`CFAPattern` via `extratags` for a valid file. `compression='zlib'` uses built-in zlib (no imagecodecs); `lzw` needs `imagecodecs`. Reopening: `TiffFile(path)`, `page.tags[code].value`. | **Chosen DNG path:** tifffile-only. `extratags` API signature captured verbatim. |
| https://pypi.org/project/rawpy/ | rawpy 0.28.0, MIT, Python>=3.11, wheels for Linux/macOS/Windows. Wrapper for LibRaw. Sample code only shows `rawpy.imread`/`postprocess` (READ). No write API documented. | **Rejected** for writing (read-only). Not used. |
| https://github.com/dnglab/dnglab | Rust CLI (`dnglab convert`, `makedng` subcommand). Prebuilt binaries incl. Windows (untested). LGPL-2.1. Not a Python library; would require shelling out to a binary and shipping it. | **Rejected** as primary (binary dependency, Windows untested, LGPL). Noted as fallback. |
| https://pypi.org/project/piexif/ | piexif 1.1.3, pure Python, supports JPEG/WebP only (`insert` into JPEG/WebP). No TIFF/DNG support. | **Rejected** (cannot write DNG tags into a TIFF). |
| https://exiftool.org/TagNames/EXIF.html | DNG-relevant tag IDs (EXIF/DNG table): PhotometricInterpretation 0x0106 (=262), value 32803 = Color Filter Array; CFARepeatPatternDim 0x828D (=33421, int16u[2], SubIFD); CFAPattern 0xA302 listed as "CFAPattern" (undef, ExifIFD) while 0x828E is listed as "CFAPattern2"; DNGVersion 0xC612 (=50706, int8u[4]); DNGBackwardVersion 0xC613 (=50707); UniqueCameraModel 0xC614 (=50708); CFAPlaneColor 0xC616; CFALayout 0xC617 (1=Rectangular); BlackLevelRepeatDim 0xC619; BlackLevel 0xC61A (=50714, rational64u[n]); WhiteLevel 0xC61D (=50717, int32u[n]); ColorMatrix1 0xC621 (=50721, rational64s[n]); AsShotNeutral 0xC628 (=50728, rational64u[n]). | Minimal DNG tag checklist (section 3). **Ambiguity flagged:** DNG spec defines CFAPattern = 33422 (0x828E); ExifTool labels 0x828E as CFAPattern2. DNG spec is authoritative for writing DNG → use 0x828E. Verify at implementation. |
| https://helpx.adobe.com/.../DNG_Spec_1_7_1_0.pdf | **403 Forbidden** — could not fetch directly. Cross-checked all required tag IDs against ExifTool EXIF/DNG table (above), which match the task-stated IDs (DNGVersion 50706, DNGBackwardVersion 50707, CFARepeatPatternDim 33421, CFAPattern 33422, PhotometricInterpretation 262→32803, WhiteLevel 50717, BlackLevel 50714, ColorMatrix1 50721, AsShotNeutral 50728). | DNG spec treated as secondary source; ExifTool table is the live citation. |
| https://www.tommertens.com/old-academic/papers/exposure_fusion_reduced.pdf (Mertens, Kautz, Van Reeth) | Exposure fusion: per-pixel quality weight map `W = C^ωC × S^ωS × E^ωE` where C=|Laplacian(grayscale)| (contrast), S=std(R,G,B) (saturation), E=∏exp(-(i-0.5)²/(2σ²)) per channel (well-exposedness, σ=0.2). Normalize weights to sum 1 per pixel, then `R = Σ Ŵ·I`. Multiresolution variant: Laplacian pyramid of images + Gaussian pyramid of weights, blend per level, collapse (avoids seams). | Fusion algorithm (section 8): `mertens_lite` = normalized per-pixel weighted average (simpler, seam risk noted); `weighted_avg` = plain average. |
| https://onlinelibrary.wiley.com/doi/10.1111/j.1467-8659.2008.01171.x | Confirms Mertens et al. exposure fusion (Computer Graphics Forum 2009), same weight-map + multiresolution blend. | Corroborates section 8. |

**Open ambiguity after research:**
- `CFAPattern` tag ID: task + DNG spec say 33422 (0x828E); ExifTool table lists 0x828E as "CFAPattern2" and 0xA302 as "CFAPattern". Resolution: write 0x828E per DNG spec (authoritative for DNG files), flag for implementation verification against a real DNG reader.
- `compression="zip"`: tifffile uses `deflate` (zlib) not a literal `zip` name; map `zip`→`deflate`, `lzw`→`lzw` (requires optional `imagecodecs`).

---

## 3. Chosen DNG-writing path

**Path:** `tifffile.imwrite(path, mosaic_array, photometric='CFA', bitspersample=N, compression=..., extratags=[<DNG tag tuples>])`, then re-open with `tifffile.TiffFile` and assert CFA tags survived.

**Justification table:**

| Option | Viable? | Reason |
|--------|---------|--------|
| `tifffile` + `extratags` | ✅ Chosen | Pure Python, prebuilt wheel, `extratags=Sequence[TagTuple]` API verified (cgohlke/tifffile docs), supports `photometric='CFA'`, lossless `zlib` without imagecodecs, re-open validation built-in. |
| exiftool post-patch via subprocess | ❌ | exiftool is an external Perl binary not guaranteed installed; not a Python dependency; fragile path handling; adds non-Python dependency. Rejected. |
| dnglab CLI (`makedng`) | ❌ | Rust binary, Windows untested, LGPL-2.1, not Python-callable; would require shipping a binary. Rejected as primary. |
| rawpy | ❌ | Confirmed read-only (LibRaw wrapper); no DNG write API. Rejected. |
| Adobe DNG SDK | ❌ | C++ SDK requiring compilation; no pure-Python-callable or prebuilt wheel path proven. Rejected per hard constraint. |

**Minimal DNG tag checklist** (tag ID, name, value, why required):

| Tag ID (dec/hex) | Name | Value | Why required |
|---|---|---|---|
| 256 / 0x0100 | ImageWidth | W | TIFF baseline; image width |
| 257 / 0x0101 | ImageLength | H | TIFF baseline; image height |
| 258 / 0x0102 | BitsPerSample | [bit_depth] | TIFF baseline; bits per sample |
| 259 / 0x0103 | Compression | 1 (none) / 5 (LZW) / 6 (JPEG) / 7 (JPEG) / 32946 (Deflate) / 32947 (Zlib) | TIFF baseline; tifffile writes this from `compression` |
| 262 / 0x0106 | PhotometricInterpretation | 32803 (CFA) | **Key DNG marker** — single-channel CFA, not grayscale/linear |
| 273 / 0x0111 | StripOffsets | — | TIFF baseline; written by tifffile |
| 277 / 0x0115 | SamplesPerPixel | 1 | Single-channel CFA |
| 279 / 0x0117 | StripByteCounts | — | TIFF baseline; written by tifffile |
| 282 / 0x011A | XResolution | (1,1) | TIFF baseline; tifffile default |
| 283 / 0x011B | YResolution | (1,1) | TIFF baseline; tifffile default |
| 296 / 0x0128 | ResolutionUnit | 1 | TIFF baseline; tifffile default |
| 33421 / 0x828D | CFARepeatPatternDim | [2, 2] | **DNG**: Bayer repeat is 2×2 |
| 33422 / 0x828E | CFAPattern | 4 bytes per pattern (e.g. RGGB=[0,1,1,2]) | **DNG**: exact Bayer color order; must match `pattern` input |
| 50706 / 0xC612 | DNGVersion | [1, 7, 1, 0] | **DNG**: identifies DNG spec version |
| 50707 / 0xC613 | DNGBackwardVersion | [1, 4, 0, 0] | **DNG**: backward compatibility |
| 50708 / 0xC614 | UniqueCameraModel | "comfyui-rggb-dng" | **DNG**: required camera model string |
| 50714 / 0xC61A | BlackLevel | [black_level] | **DNG**: sensor black level |
| 50717 / 0xC61D | WhiteLevel | [white_level] | **DNG**: sensor white level |
| 50721 / 0xC621 | ColorMatrix1 | identity 3×3 | **DNG**: camera→XYZ matrix (identity acceptable for synthetic) |
| 50728 / 0xC628 | AsShotNeutral | [1,1,1] | **DNG**: as-shot white balance neutral |

Note: `CFAPlaneColor` (0xC616) and `CFALayout` (0xC617=1 Rectangular) are optional but recommended; include them for robustness.

**Data types for extratags (tifffile `DATATYPE`):** int16u for CFARepeatPatternDim/BlackLevelRepeatDim; int8u for CFAPattern; int8u[4] for DNGVersion/DNGBackwardVersion; string for UniqueCameraModel; rational64u for BlackLevel/WhiteLevel/AsShotNeutral; rational64s[9] for ColorMatrix1. tifffile `TagTuple` = `(code, dtype, count, value, writeonce)`.

---

## 4. Dependency verdict

Final third-party packages (Minimal):
- `numpy` (ComfyUI bundles it; declared for Manager `pip install` completeness)
- `tifffile` (required; lossless `zlib`/`deflate` via built-in `zlib`)

Optional (gated behind `lzw` compression, not imported by default):
- `imagecodecs` (only if `compression="lzw"` is selected)

`requirements.txt`:
```
numpy
tifffile
```

`pyproject.toml` `[project.dependencies]`:
```toml
dependencies = [
    "numpy",
    "tifffile",
]
```

No Adobe SDK, no dnglab binary, no rawpy, no piexif, no exiftool dependency.

---

## 5. Repo tree

```
comfyui-rggb-dng/                     # pack root (= custom_nodes/comfyui-rggb-dng when installed)
├── __init__.py                       # NODE_CLASS_MAPPINGS, NODE_DISPLAY_NAME_MAPPINGS, __all__
├── nodes/
│   ├── __init__.py                   # package marker (optional)
│   ├── merge.py                      # RGGBMergeToMosaic node
│   └── save.py                       # RGGBSaveDNG node
├── types.py                          # RGGB_MOSAIC dataclass (shared custom type)
├── pyproject.toml                    # PEP 621 + [tool.comfy]
├── requirements.txt                  # numpy, tifffile
├── README.md
└── LICENSE                           # MIT (optional but recommended)
```

Note: `__init__.py` imports nodes from `nodes/merge.py` and `nodes/save.py`. Manager installs the whole directory into `custom_nodes/comfyui-rggb-dng/`; uninstall = delete directory. No symlinks, no post-install steps.

---

## 6. pyproject.toml skeleton

```toml
[project]
name = "comfyui-rggb-dng"
version = "1.0.0"
description = "Merge bracketed exposures into a single-channel Bayer (RGGB) mosaic and save as a true CFA DNG."
readme = "README.md"
license = { file = "LICENSE" }
requires-python = ">=3.9"
dependencies = [
    "numpy",
    "tifffile",
]

[project.urls]
Repository = "https://github.com/<user>/comfyui-rggb-dng"
Documentation = "https://github.com/<user>/comfyui-rggb-dng#readme"
"Bug Tracker" = "https://github.com/<user>/comfyui-rggb-dng/issues"

[tool.comfy]
PublisherId = "<user>"
DisplayName = "comfyui-rggb-dng"
Icon = ""
requires-comfyui = ">=1.0.0"
```

Replace `<user>` with the publisher's GitHub username (required by Comfy Registry).

---

## 7. Node interface tables

### Node 1 — `RGGBMergeToMosaic`

| Attribute | Value |
|-----------|-------|
| Class name | `RGGBMergeToMosaic` |
| Unique map key | `"RGGBMergeToMosaic"` |
| Display name | `"RGGB Merge To Mosaic"` |
| Category | `"image/rggb"` |
| `FUNCTION` | `"execute"` |
| `OUTPUT_NODE` | `False` (not set / not an output node) |

**`INPUT_TYPES`:**
- `required`:
  - `baseline`: `("IMAGE", {})`
  - `under_1`: `("IMAGE", {})`
  - `over_1`: `("IMAGE", {})`
  - `pattern`: `(["RGGB", "GRBG", "GBRG", "BGGR"], {"default": "RGGB"})`  ← COMBO as list[str]
  - `bit_depth`: `([8, 10, 12, 16], {"default": 16})`  ← COMBO as list[int] (doc shows COMBO = list[str]; for ints use string options or INT widget — decide: use `([8,10,12,16], {})` as COMBO; document that values arrive as str if COMBO, or use INT widget)
  - `fusion_method`: `(["mertens_lite", "weighted_avg"], {"default": "mertens_lite"})`
- `optional`:
  - `under_2`: `("IMAGE", {})`
  - `over_2`: `("IMAGE", {})`

**Optional-input handling (documented per docs.comfy.org/server_overview):** optional inputs are passed to `execute()` only if connected. To detect disconnection, give the parameter a default of `None` in the function signature (`def execute(self, baseline, under_1, over_1, pattern, bit_depth, fusion_method, under_2=None, over_2=None, **kwargs)`) and treat `None` as "not connected". Any connected optional image is included; disconnected ones are omitted from the stack. (If the implementation needs to distinguish "connected but empty" vs "not connected", capture via `**kwargs` and check key presence — flag as implementation note.)

**`RETURN_TYPES`:** `("RGGB_MOSAIC", "IMAGE")`  — custom type + optional preview
**`RETURN_NAMES`:** `("mosaic", "preview")`
**Preview:** Include a post-demosaic-lite `IMAGE` preview (nearest-neighbor / bilinear upscale of mosaic to RGB for viewing). Tradeoff: adds a lightweight demosaic step purely for UI feedback; does not affect the saved DNG. Decided: **include** (mirrors SaveImage preview UX, low cost). If the coding agent prefers to minimize scope, preview can be dropped — mark as optional.

### Node 2 — `RGGBSaveDNG`

| Attribute | Value |
|-----------|-------|
| Class name | `RGGBSaveDNG` |
| Unique map key | `"RGGBSaveDNG"` |
| Display name | `"RGGB Save DNG"` |
| Category | `"image/rggb"` |
| `FUNCTION` | `"save_dng"` |
| `OUTPUT_NODE` | `True` |

**`INPUT_TYPES`:**
- `required`:
  - `mosaic`: `("RGGB_MOSAIC", {"forceInput": True})`
  - `filename_prefix`: `("STRING", {"default": "rggb_dng/ComfyUI"})`  ← mirrors SaveImage default style; supports `%date:yyyy-MM-dd%` tokens
  - `unique_camera_model`: `("STRING", {"default": "comfyui-rggb-dng"})`  ← DNG-required camera model string
  - `make`: `("STRING", {"default": "ComfyUI"})`  ← EXIF Make tag
  - `model`: `("STRING", {"default": "rggb-dng"})`  ← EXIF Model tag
- `optional`: none required
- `hidden`: `prompt`: `"PROMPT"`, `extra_pnginfo`: `"EXTRA_PNGINFO"`
- `compression`: `(["none", "zlib", "zip", "lzw"], {"default": "zlib"})`
- `save_metadata`: `("BOOLEAN", {"default": True})`

**`RETURN_TYPES`:** `()` — save nodes return no graph outputs
**`RETURN_NAMES`:** `()`
**Return value:** `{"ui": {"dng": [results]}, "result": ()}` where each result = `{"filename","subfolder","type":"output"}` — mirroring `SaveImage`'s `{"ui": {...}, "result": ...}` contract. (SaveImage also returns the images tuple in `result`; for a save-only node `result` can be `()`.)

**Behavior:** save to `folder_paths.get_output_directory()` via `folder_paths.get_save_image_path(filename_prefix, output_dir)`; write `.dng` via tifffile; log output path; do not auto-delete prior files (SaveImage does not).

**COMBO note:** The datatypes doc defines COMBO output value as `str`. For `bit_depth` (ints) and `compression`, either use COMBO with string options (`["8","10","12","16"]`) and cast to int in `execute()`, or use `INT` widgets. Decision: use COMBO for all dropdowns and cast in `execute()`; document this.

---

## 8. Algorithm pseudocode

### Fusion (`mertens_lite`)
```
inputs = [baseline, under_1, over_1] + ([under_2] if connected) + ([over_2] if connected)
# each: torch.Tensor [B,H,W,3] float32 [0,1]; require B==1, same H,W
stack = concat(inputs, dim=0)  # [N,H,W,3] float32

if linear_hint:  # optional addendum input, default False
    stack = stack ^ 2.2   # approx sRGB->linear (engineering judgment; no source cited)

N = stack.shape[0]

# quality measures per pixel (H,W) per frame
gray = mean(stack, axis=3)  # [N,H,W]
contrast = abs(laplacian(gray))  # [N,H,W]  (3x3 Laplacian kernel)
saturation = std(stack, axis=3)  # [N,H,W]
well = prod over channels c of exp(-(stack[...,c]-0.5)^2 / (2*0.2^2))  # [N,H,W]

W = contrast^wC * saturation^wS * well^wE   # [N,H,W], default exponents 1
W = W / sum(W, axis=0, keepdims=True)      # normalize to sum 1 per pixel

fused = sum(W * stack, axis=0)             # [H,W,3] float32 [0,1]
fused = clip(fused, 0, 1)
```

### Fusion (`weighted_avg`)
```
fused = mean(stack, axis=0)  # simple average, clip [0,1]
```

### Scale to bit depth
```
maxval = 2**bit_depth - 1
white_level = maxval - 1   # leave 1 LSB headroom
black_level = 0
scaled = round(fused * white_level)   # [H,W,3] -> then mosaic picks single channel
cast to uint16 (bit_depth 16) / uint8 (bit_depth 8) / etc.
```

### Mosaic (single-channel CFA)
```
# pattern map: R=0, G=1, B=2
PATTERNS = {
  "RGGB": [[0,1],[1,2]],
  "GRBG": [[1,0],[2,1]],
  "GBRG": [[1,2],[0,1]],
  "BGGR": [[2,1],[1,0]],
}
pat = PATTERNS[pattern]  # 2x2
mosaic = zeros((H,W), dtype=out_dtype)
for y in 0..H-1:
  for x in 0..W-1:
    c = pat[y%2][x%2]
    mosaic[y,x] = scaled[y,x,c]
```

### Package `RGGB_MOSAIC`
```
RGGB_MOSAIC(mosaic=np.ndarray (H,W), pattern=str, bit_depth=int,
            black_level=int, white_level=int, width=W, height=H)
```
Passed through ComfyUI unchanged (custom python object, `forceInput=True` on consumer side).

### SaveDNG
```
array = mosaic.mosaic  # (H,W) uintN
extratags = [
  (33421, int16u, 2, [2,2], True),           # CFARepeatPatternDim (derived: always [2,2] for Bayer)
  (33422, int8u, 4, cfapattern_bytes, True), # CFAPattern (derived from `pattern` input)
  (50706, int8u, 4, [1,7,1,0], True),        # DNGVersion (hardcoded spec constant)
  (50707, int8u, 4, [1,4,0,0], True),        # DNGBackwardVersion (hardcoded spec constant)
  (50708, str, ..., unique_camera_model, True), # UniqueCameraModel (from node input)
  (256, int32u, 1, [W], True),               # ImageWidth
  (257, int32u, 1, [H], True),               # ImageLength
  (271, str, ..., make, True),               # Make (from node input)
  (272, str, ..., model, True),              # Model (from node input)
  (50714, rational64u, 1, [black_level], True), # BlackLevel (from RGGB_MOSAIC payload)
  (50717, rational64u, 1, [white_level], True), # WhiteLevel (from RGGB_MOSAIC payload)
  (50721, rational64s, 9, identity3x3, True),   # ColorMatrix1 (hardcoded identity)
  (50728, rational64u, 3, [1,1,1], True),       # AsShotNeutral (hardcoded [1,1,1])
  (262, int16u, 1, [32803], True),              # PhotometricInterpretation (redundant with photometric='CFA')
]
tifffile.imwrite(path, array[None,:,:], photometric='CFA', bitspersample=bit_depth,
                 compression=..., extratags=extratags, description=json if save_metadata)
# post-validate
with TiffFile(path) as tif:
    assert tif.pages[0].tags['PhotometricInterpretation'].value == 32803
    assert tif.pages[0].tags['CFAPattern'].value == expected
```

---

## 9. Open risks & test plan

**Risks:**
1. **CFAPattern tag ID ambiguity** (0x828E vs 0xA302). Mitigation: write 0x828E per DNG spec; smoke test asserts value; if a real DNG reader rejects, switch to 0xA302.
2. **tifffile `photometric='CFA'` + `extratags` interaction** — must confirm tifffile doesn't overwrite PhotometricInterpretation with 1 (minisblack). Mitigation: post-validation assert.
3. **`lzw` compression needs `imagecodecs`** — not in base deps. Mitigation: gate `lzw` behind a try/import; fall back to `zlib` with a warning if `imagecodecs` missing.
4. **Batch handling** — ComfyUI images are `[B,H,W,3]`; node assumes B==1 or broadcasts. Document B==1 requirement; raise `RuntimeError` on mismatched H/W.
5. **8-bit source ceiling** — LoadImage truncates 16-bit PNG to 8-bit. Stated in README as known limitation; fusion cannot recover clipped data.

**Smoke test (coding agent should run):**
1. Create 3 solid-color 64×64 images (e.g. red, green, blue constants) as `IMAGE` tensors float32 [0,1].
2. Run `RGGBMergeToMosaic` with pattern="RGGB", bit_depth=16, fusion_method="mertens_lite".
3. Assert output is `RGGB_MOSAIC` with `.mosaic.shape == (64,64)`, dtype uint16, pattern=="RGGB".
4. Run `RGGBSaveDNG` with filename_prefix="test_rggb".
5. Assert a `.dng` file appears under `output/`.
6. Re-open with `tifffile.TiffFile` and assert:
   - `pages[0].tags['PhotometricInterpretation'].value == 32803`
   - `pages[0].tags['CFAPattern'].value` equals expected RGGB bytes `[0,1,1,2]`
   - `pages[0].tags['CFARepeatPatternDim'].value == [2,2]`
   - `pages[0].tags['DNGVersion'].value == [1,7,1,0]`
7. Verify mosaic content: at (0,0) (R position) value equals baseline red channel; at (0,1) (G) equals green channel.

---

## 10. Explicit non-goals

- **No Linear DNG:** output is a true single-channel CFA DNG (PhotometricInterpretation=32803), not Linear DNG (34892).
- **No demosaicing / no color correction pipeline:** the mosaic is stored as-is; no RGB reconstruction, no white balance, no color matrix application beyond embedding ColorMatrix1=identity.
- **No sensor-authentic metadata:** `UniqueCameraModel` is synthetic ("comfyui-rggb-dng"); file is RAW-like/editable, not from a real sensor.
- **No HDR radiance map:** exposure fusion produces a display-referred single image; it does not extend dynamic range or produce an HDR intermediate (per Mertens et al.).
- **No Adobe DNG SDK, no dnglab binary, no rawpy write, no exiftool dependency.**
- **No frontend/JavaScript:** pure backend Python nodes; `WEB_DIRECTORY` not used.

---

## Addendum — input semantics (research findings)

1. **LoadImage 8-bit ceiling:** Confirmed from ComfyUI `nodes.py` (LoadImage.load_image, line 1793): `image = np.array(image).astype(np.float32) / 255.0` after PIL `convert("RGB")`. A 16-bit PNG is truncated to 8-bit during PIL→numpy→/255. The bracket is therefore effectively 8-bit; the merge node fuses exposures but cannot recover clipped highlight/shadow data. State this as a known README limitation.
2. **`linear_hint` input:** Recommended: add optional BOOLEAN `linear_hint` (default `False`, label "apply sRGB→linear before fusion"). Fusing in linear vs display-referred space changes the result (emphasizes midtones differently); no authoritative source found for a specific recommendation — marked as "engineering judgment," default `False` to keep behavior predictable with display-referred brackets.
