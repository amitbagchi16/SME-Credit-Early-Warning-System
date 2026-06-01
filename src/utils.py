"""
Utility functions for exports and formatting.
"""

from __future__ import annotations

from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
import pandas as pd


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


def build_export_zip(files: dict[str, pd.DataFrame]) -> bytes:
    buffer = BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as zf:
        for filename, df in files.items():
            zf.writestr(filename, df.to_csv(index=False))
    buffer.seek(0)
    return buffer.getvalue()
