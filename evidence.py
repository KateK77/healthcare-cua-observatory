"""Seekable, immutable ZIP archives split into bounded Git objects."""
import gzip
import io
import json
import re
import zipfile
from functools import lru_cache
from pathlib import Path

ROOT=Path(__file__).parent/'data/archives'

@lru_cache(maxsize=12)
def archive_index(slug):
    if not re.fullmatch(r'[a-z0-9-]+',slug):raise KeyError(slug)
    path=ROOT/slug/'index.json.gz'
    if not path.exists():raise KeyError(slug)
    return json.loads(gzip.decompress(path.read_bytes()))

class Parts(io.RawIOBase):
    def __init__(self,slug):
        self.root=ROOT/slug;self.meta=archive_index(slug);self.position=0
    def seekable(self):return True
    def readable(self):return True
    def tell(self):return self.position
    def seek(self,offset,whence=0):
        position=offset if whence==0 else self.position+offset if whence==1 else self.meta['size']+offset
        if position<0:raise ValueError('Negative seek')
        self.position=position;return position
    def read(self,size=-1):
        remaining=max(0,self.meta['size']-self.position)
        if size<0:size=remaining
        size=min(size,remaining);chunks=[];unit=self.meta['part_size']
        while size:
            number,offset=divmod(self.position,unit);take=min(size,unit-offset)
            with (self.root/f'part-{number:04d}').open('rb') as f:
                f.seek(offset);chunk=f.read(take)
            if len(chunk)!=take:raise IOError('Incomplete evidence archive')
            chunks.append(chunk);self.position+=take;size-=take
        return b''.join(chunks)

def read_source(slug,sha):
    if not re.fullmatch('[0-9a-f]{64}',sha):raise KeyError(sha)
    with Parts(slug) as stream,zipfile.ZipFile(stream) as archive:
        return archive.read(sha)
