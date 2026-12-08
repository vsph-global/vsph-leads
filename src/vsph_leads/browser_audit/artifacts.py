"""Managed PNG-only storage. IDs, not caller-selected paths, locate artifacts."""
import hashlib
import os
import re
import stat
from pathlib import Path
from uuid import UUID

from .capture import MAX_PNG
from .contracts import ArtifactRead

MAX_STORAGE = 64 * 1024 * 1024
PNG = b'\x89PNG\r\n\x1a\n'
NAME = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.(?:png|tmp)$')


def regular(info: os.stat_result) -> bool:
    return stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and not (
        getattr(info,'st_file_attributes',0) & getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0x400))


class Artifacts:
    def __init__(self, db: Path):
        db=db.resolve()
        self.root=db.parent/(db.name+'.browser-artifacts')

    def directory(self, create: bool = False):
        if create:
            self.root.mkdir(mode=0o700,exist_ok=True)
        info=self.root.lstat()
        if not stat.S_ISDIR(info.st_mode) or self.root.is_symlink() or (
            getattr(info,'st_file_attributes',0) & getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0x400)):
            raise ValueError('Unsafe managed artifact root')
        if self.root.resolve()!=self.root:
            raise ValueError('Unsafe managed artifact root')

    def path(self, artifact_id: str, extension: str = 'png') -> Path:
        if str(UUID(artifact_id))!=artifact_id or extension not in ('png','tmp'):
            raise ValueError('Invalid artifact identifier')
        return self.root/(artifact_id+'.'+extension)

    def reconcile(self, committed: set[str], new_bytes: int):
        """Run only under the database's exclusive write transaction."""
        self.directory(True)
        total=0
        for entry in self.root.iterdir():
            info=entry.lstat()
            if not NAME.fullmatch(entry.name) or not regular(info):
                raise ValueError('Unexpected managed artifact entry')
            if entry.suffix=='.tmp' or entry.stem not in committed:
                entry.unlink()
            else:
                total+=info.st_size
        if total+new_bytes>MAX_STORAGE:
            raise ValueError('Managed screenshot quota exhausted')

    def write(self, meta: ArtifactRead, png: bytes):
        self.directory()
        if not png.startswith(PNG) or len(png)!=meta.byte_size or len(png)>MAX_PNG or hashlib.sha256(png).hexdigest()!=meta.sha256:
            raise ValueError('Invalid screenshot bytes')
        temp=self.path(meta.id,'tmp')
        final=self.path(meta.id)
        if final.exists() or final.is_symlink():
            raise ValueError('Artifact already exists')
        created=False
        try:
            with temp.open('xb') as f:
                created=True
                f.write(png)
                f.flush()
                os.fsync(f.fileno())
            temp.replace(final)
        finally:
            if created:
                temp.unlink(missing_ok=True)

    def remove(self, artifact_id: str):
        self.directory()
        self.path(artifact_id).unlink(missing_ok=True)

    def read(self, meta: ArtifactRead) -> bytes:
        self.directory()
        path=self.path(meta.id)
        info=path.lstat()
        if not regular(info) or info.st_size!=meta.byte_size or info.st_size>MAX_PNG:
            raise ValueError('Invalid managed artifact')
        flags=os.O_RDONLY|getattr(os,'O_BINARY',0)|getattr(os,'O_NOFOLLOW',0)
        fd=os.open(path,flags)
        with os.fdopen(fd,'rb') as f:
            current=os.fstat(f.fileno())
            if not regular(current) or (info.st_dev,info.st_ino)!=(current.st_dev,current.st_ino):
                raise ValueError('Artifact changed during read')
            data=f.read(MAX_PNG+1)
        if not data.startswith(PNG) or len(data)!=meta.byte_size or hashlib.sha256(data).hexdigest()!=meta.sha256:
            raise ValueError('Artifact integrity check failed')
        return data
