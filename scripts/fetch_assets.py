"""Install the public OFL-licensed Inter variable Latin font from a pinned package."""
from pathlib import Path
from urllib.request import urlopen
from tempfile import NamedTemporaryFile
import os
import struct
import io
import tarfile
ROOT=Path(__file__).resolve().parents[1]
FONT=ROOT/'static'/'inter.woff2'
URL='https://cdn.jsdelivr.net/npm/@fontsource-variable/inter@5.2.6/files/inter-latin-wght-normal.woff2'
def valid(data):
    return len(data)>10000 and data[:4]==b'wOF2' and struct.unpack('>I',data[8:12])[0]==len(data)
if not FONT.is_file() or not valid(FONT.read_bytes()):
    try:
        with urlopen(URL,timeout=25) as response:data=response.read(500000)
        if not valid(data):raise ValueError("Inter WOFF2 no válido")
    except (OSError,ValueError):
        package="https://registry.npmjs.org/@fontsource-variable/inter/-/inter-5.2.6.tgz"
        with urlopen(package,timeout=30) as response:raw=response.read(8_000_000)
        with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz") as archive:
            member=archive.getmember("package/files/inter-latin-wght-normal.woff2")
            if not member.isfile() or member.size>500000:raise RuntimeError("Fuente Inter no válida.")
            data=archive.extractfile(member).read()
    if not valid(data):raise RuntimeError('No se pudo verificar el archivo Inter WOFF2.')
    with NamedTemporaryFile(dir=FONT.parent,delete=False) as tmp:
        tmp.write(data);path=tmp.name
    os.chmod(path,0o644);os.replace(path,FONT)
print('Inter disponible:',FONT.name)
