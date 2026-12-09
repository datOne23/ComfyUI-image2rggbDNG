from .nodes.merge import RGGBMergeToMosaic
from .nodes.save import RGGBSaveDNG


NODE_CLASS_MAPPINGS = {
    "RGGBMergeToMosaic": RGGBMergeToMosaic,
    "RGGBSaveDNG": RGGBSaveDNG,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "RGGBMergeToMosaic": "RGGB Merge To Mosaic",
    "RGGBSaveDNG": "RGGB Save DNG",
}

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]
