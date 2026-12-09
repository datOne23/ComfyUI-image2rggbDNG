from dataclasses import dataclass

import numpy as np


@dataclass
class RGGB_MOSAIC:
    mosaic: np.ndarray
    pattern: str
    bit_depth: int
    black_level: int
    white_level: int
    width: int
    height: int
