import json
import os

import numpy as np
import tifffile

from ..rggb_types import RGGB_MOSAIC


def _get_folder_paths():
    import folder_paths

    return folder_paths


PATTERN_TO_CFA = {
    "RGGB": [0, 1, 1, 2],
    "GRBG": [1, 0, 2, 1],
    "GBRG": [1, 2, 0, 1],
    "BGGR": [2, 1, 1, 0],
}


def _resolve_compression(name):
    name = str(name).lower()
    if name == "none":
        return None, None
    if name == "zlib":
        return "zlib", None
    if name == "zip":
        # tifffile uses 'deflate' (zlib) for ZIP/deflate compression
        return "deflate", "compression 'zip' mapped to 'deflate' (zlib)"
    if name == "lzw":
        try:
            import imagecodecs  # noqa: F401
        except Exception:
            return "zlib", "compression 'lzw' requested but imagecodecs is unavailable; falling back to 'zlib'"
        return "lzw", None
    return "zlib", f"unknown compression '{name}', falling back to 'zlib'"


class RGGBSaveDNG:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "mosaic": ("RGGB_MOSAIC", {"forceInput": True}),
                "filename_prefix": ("STRING", {"default": "rggb_dng/ComfyUI"}),
                "unique_camera_model": ("STRING", {"default": "comfyui-rggb-dng"}),
                "make": ("STRING", {"default": "ComfyUI"}),
                "model": ("STRING", {"default": "rggb-dng"}),
                "compression": (["none", "zlib", "zip", "lzw"], {"default": "zlib"}),
                "save_metadata": ("BOOLEAN", {"default": True}),
            },
            "hidden": {
                "prompt": "PROMPT",
                "extra_pnginfo": "EXTRA_PNGINFO",
            },
        }

    RETURN_TYPES = ()
    FUNCTION = "save_dng"
    OUTPUT_NODE = True
    CATEGORY = "image/rggb"

    def save_dng(
        self,
        mosaic,
        filename_prefix="rggb_dng/ComfyUI",
        unique_camera_model="comfyui-rggb-dng",
        make="ComfyUI",
        model="rggb-dng",
        compression="zlib",
        save_metadata=True,
        prompt=None,
        extra_pnginfo=None,
    ):
        if not isinstance(mosaic, RGGB_MOSAIC):
            raise RuntimeError("Input 'mosaic' must be an RGGB_MOSAIC payload from RGGBMergeToMosaic")

        arr = np.asarray(mosaic.mosaic)
        if arr.ndim != 2:
            raise RuntimeError(f"Mosaic must be a single-channel 2D array (H,W), got shape {arr.shape}")

        h, w = int(arr.shape[0]), int(arr.shape[1])
        bit_depth = int(mosaic.bit_depth)
        pattern = str(mosaic.pattern)
        if pattern not in PATTERN_TO_CFA:
            raise RuntimeError(f"Unsupported pattern: {pattern}")

        maxval = (2 ** bit_depth) - 1
        black_level = int(mosaic.black_level)
        white_level = int(mosaic.white_level)
        if white_level <= 0 or white_level > maxval:
            white_level = maxval
        if black_level < 0 or black_level >= white_level:
            black_level = 0

        if bit_depth <= 8:
            out = np.clip(arr, 0, 255).astype(np.uint8)
        else:
            out = np.clip(arr, 0, 65535).astype(np.uint16)

        output_dir = _get_folder_paths().get_output_directory()
        full_output_folder, filename, counter, subfolder, filename_prefix = _get_folder_paths().get_save_image_path(
            filename_prefix, output_dir, w, h
        )

        comp, comp_note = _resolve_compression(compression)
        if comp_note:
            print(f"[RGGBSaveDNG] {comp_note}")

        cfapattern = PATTERN_TO_CFA[pattern]
        # DNG/TIFF tag tuples: (code, dtype, count, value, writeonce)
        # dtype: 1=BYTE,2=ASCII,3=SHORT,4=LONG,5=RATIONAL,10=SRATIONAL
        unique_camera_model = str(unique_camera_model)
        make = str(make)
        model = str(model)
        extratags = [
            (33421, 3, 2, [2, 2], True),  # CFARepeatPatternDim (SHORT[2])
            (33422, 1, 4, cfapattern, True),  # CFAPattern (BYTE[4], DNG spec 0x828E)
            (50706, 1, 4, [1, 7, 1, 0], True),  # DNGVersion
            (50707, 1, 4, [1, 4, 0, 0], True),  # DNGBackwardVersion
            (50708, 2, len(unique_camera_model) + 1, unique_camera_model, True),  # UniqueCameraModel (ASCII)
            (271, 2, len(make) + 1, make, True),  # Make
            (272, 2, len(model) + 1, model, True),  # Model
            (50714, 5, 1, [int(black_level), 1], True),  # BlackLevel (RATIONAL[1])
            (50717, 5, 1, [int(white_level), 1], True),  # WhiteLevel (RATIONAL[1])
            (50721, 10, 9, [1, 1, 0, 1, 0, 1, 0, 1, 1, 1, 0, 1, 0, 1, 0, 1, 1, 1], True),  # ColorMatrix1 identity (SRATIONAL[9])
            (50728, 5, 3, [1, 1, 1, 1, 1, 1], True),  # AsShotNeutral (RATIONAL[3])
            (50778, 3, 1, [21], True),  # CalibrationIlluminant1 = D65
            (50710, 1, 3, [0, 1, 2], True),  # CFAPlaneColor
            (50711, 3, 1, [1], True),  # CFALayout = Rectangular
        ]

        metadata = None
        if save_metadata:
            meta = {
                "pattern": pattern,
                "bit_depth": bit_depth,
                "black_level": black_level,
                "white_level": white_level,
                "width": w,
                "height": h,
                "unique_camera_model": unique_camera_model,
                "make": make,
                "model": model,
            }
            if prompt is not None:
                meta["prompt"] = prompt
            if extra_pnginfo is not None:
                meta["extra_pnginfo"] = extra_pnginfo
            try:
                metadata = json.dumps(meta, ensure_ascii=False)
            except Exception:
                metadata = json.dumps({k: str(v) for k, v in meta.items()}, ensure_ascii=False)

        file = f"{filename}_{counter:05}_.dng"
        path = os.path.join(full_output_folder, file)

        # Write single-channel CFA mosaic.
        # For 10/12-bit logical depth we store in a uint16 container (BitsPerSample 16)
        # and record the logical range via WhiteLevel/BlackLevel + metadata.
        container_bits = 8 if bit_depth <= 8 else 16
        write_kwargs = dict(
            photometric="CFA",
            planarconfig="contig",
            compression=comp,
            description=metadata,
            extratags=extratags,
            metadata=None,
            bitspersample=container_bits,
        )
        clean_kwargs = {k: v for k, v in write_kwargs.items() if v is not None}

        tifffile.imwrite(path, out, **clean_kwargs)

        # Post-validate
        with tifffile.TiffFile(path) as tif:
            page = tif.pages[0]
            pi = page.tags.get("PhotometricInterpretation")
            pi_val = pi.value if pi is not None else None
            if pi_val != 32803:
                raise RuntimeError(f"DNG validation failed: PhotometricInterpretation={pi_val}, expected 32803")
            cfa = page.tags.get("CFAPattern")
            cfa_val = list(cfa.value) if cfa is not None else None
            if cfa_val != cfapattern:
                # Some readers expose as bytes/tuples; normalize
                try:
                    cfa_norm = [int(x) for x in cfa_val]
                except Exception:
                    cfa_norm = cfa_val
                if cfa_norm != cfapattern:
                    raise RuntimeError(f"DNG validation failed: CFAPattern={cfa_norm}, expected {cfapattern}")
            cfa_dim = page.tags.get("CFARepeatPatternDim")
            cfa_dim_val = list(cfa_dim.value) if cfa_dim is not None else None
            if cfa_dim_val != [2, 2]:
                raise RuntimeError(f"DNG validation failed: CFARepeatPatternDim={cfa_dim_val}, expected [2,2]")

        print(f"[RGGBSaveDNG] Saved DNG: {path} ({w}x{h}, bit_depth={bit_depth}, pattern={pattern}, compression={comp or 'none'})")
        result = {"filename": file, "subfolder": subfolder, "type": "output"}
        return {"ui": {"dng": [result]}, "result": ()}
