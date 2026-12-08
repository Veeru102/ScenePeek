"""A finalized video's worker scratch is dropped (it is regenerable from object storage)."""

from sqlalchemy.orm import Session

from scenepeek.core.config import get_settings
from scenepeek.models import Video, VideoChunk
from scenepeek.models.chunk import ChunkStatus
from scenepeek.pipeline.index import finalize_and_release


def _video(s, chunk_status):
    v = Video(title="v", original_key="k", status="processing")
    s.add(v)
    s.flush()
    s.add(VideoChunk(video_id=v.id, index=0, start_s=0, end_s=60, status=chunk_status))
    s.commit()
    return v


def _scratch(root, vid):
    d = root / str(vid) / "work" / "chunk_0"
    d.mkdir(parents=True)
    (d / "audio.wav").write_bytes(b"x")
    (root / str(vid) / "web.mp4").write_bytes(b"x")
    return root / str(vid)


def test_scratch_dropped_only_when_the_video_finalizes(engine, tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "media_cache_dir", tmp_path)
    with Session(engine) as s:
        pending = _video(s, ChunkStatus.RUNNING)
        d1 = _scratch(tmp_path, pending.id)
        finalize_and_release(s, pending)
        assert d1.exists() and s.get(Video, pending.id).status == "processing"

        done = _video(s, ChunkStatus.DONE)
        d2 = _scratch(tmp_path, done.id)
        finalize_and_release(s, done)
        s.expire_all()
        assert not d2.exists() and s.get(Video, done.id).status == "ready"


def test_keep_media_cache_opts_out(engine, tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "media_cache_dir", tmp_path)
    monkeypatch.setattr(get_settings(), "keep_media_cache", True)
    with Session(engine) as s:
        v = _video(s, ChunkStatus.DONE)
        d = _scratch(tmp_path, v.id)
        finalize_and_release(s, v)
        assert d.exists()
