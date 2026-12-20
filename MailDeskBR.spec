# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files

from pathlib import Path
import platformdirs
datas = [(str(Path(platformdirs.__file__).parent), 'platformdirs')]
datas += collect_data_files('maildesk')


a = Analysis(
    ['launch.py'],
    pathex=['src', 'builddeps'],
    binaries=[],
    datas=datas,
    hiddenimports=['keyring.backends.Windows'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['matplotlib', 'pandas', 'numpy', 'pytest', 'IPython', 'jupyter', 'notebook', 'zmq', 'scipy', 'tkinter', 'PyQt5', 'PyQt6', 'jupyter_client', 'debugpy', 'jupyter_core', 'ipykernel','torch','tensorflow','jax','transformers','sklearn','keras','boto3','botocore','opentelemetry','sentry_sdk','grpc','fastapi','flask','django','azure','langchain','cv2','spacy','onnxruntime','openai','datasets','mlflow','triton','google.cloud','huggingface_hub','pydantic','httpx','aiohttp','ray','distributed','dask','fsspec','numba','pyspark','tornado'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='MailDesk',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    # UPX compression can make Windows Defender inspect every Qt DLL at launch.
    # Leaving DLLs uncompressed improves startup reliability and launch time.
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='MailDesk',
)




