# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['C:/Proyectos/Plataforma_Procesos/app.py'],
    pathex=[],
    binaries=[],
    datas=[('C:/Proyectos/Plataforma_Procesos/.venv/lib/site-packages/customtkinter', 'customtkinter'), ('C:/Proyectos/Plataforma_Procesos/configuracion', 'configuracion'), ('C:/Proyectos/Plataforma_Procesos/BANCOLOMBIA MANUAL DE MARCA.pdf', '.'), ('C:/Proyectos/Proyecto_Comisiones/motor', 'motor'), ('C:/Proyectos/Proyecto_Inversiones/src', 'src')],
    hiddenimports=['customtkinter', 'pandas', 'openpyxl', 'pyyaml', 'yaml', 'pdfplumber', 'pdfminer', 'pdfminer.six', 'pypdfium2', 'pyodbc', 'xlsxwriter', 'pyxlsb', 'PIL', 'PIL.ImageTk'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='PlataformaProcesos',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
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
    upx=True,
    upx_exclude=[],
    name='PlataformaProcesos',
)
