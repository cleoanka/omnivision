"""Config yükleme, nokta-yol erişimi ve derin birleştirme testleri."""

from pathlib import Path

import pytest

from core.config import Config
from core.pipeline import Pipeline, validate_config_update

SAMPLE = """
model: yolo26x.pt
confidence: 0.35
modules:
  tracking: true
  speed: false
nested:
  a:
    b: 1
"""


def _write_cfg(tmp_path: Path) -> Path:
    p = tmp_path / "config.yaml"
    p.write_text(SAMPLE, encoding="utf-8")
    return p


def test_dotted_get(tmp_path):
    cfg = Config(_write_cfg(tmp_path))
    assert cfg.get("model") == "yolo26x.pt"
    assert cfg.get("modules.tracking") is True
    assert cfg.get("modules.speed") is False
    assert cfg.get("nested.a.b") == 1
    assert cfg.get("yok.bir.sey", "default") == "default"


def test_deep_merge_update_preserves_siblings(tmp_path):
    cfg = Config(_write_cfg(tmp_path))
    cfg.update({"modules": {"speed": True}}, persist=False)
    # speed güncellendi ama tracking korundu
    assert cfg.get("modules.speed") is True
    assert cfg.get("modules.tracking") is True


def test_update_persists_to_disk(tmp_path):
    path = _write_cfg(tmp_path)
    cfg = Config(path)
    cfg.update({"confidence": 0.5}, persist=True)
    reloaded = Config(path)
    assert reloaded.get("confidence") == 0.5


def test_validate_config_update_allowlist():
    validate_config_update({"confidence": 0.3, "modules": {"speed": True}})
    validate_config_update({"model": "yolo26n.pt"})
    for bad in (
        {"export_dir": "/tmp/x"},
        {"server": {"host": "0.0.0.0"}},
        {"unknown_key": 1},
        {"model": "../evil.pt"},
        {"model": "/abs/path/model.pt"},
        {"model": "https://example.com/m.pt"},
        {"model": "model.pth"},
        {"modules": "on"},
    ):
        with pytest.raises(ValueError):
            validate_config_update(bad)


def test_pipeline_apply_config_rejects_before_persisting(tmp_path):
    # Kamera/model açmadan yalnız config'i taşıyan bir Pipeline; reddedilen
    # güncelleme diske hiç yazılmamalı (export_dir/model yolu kalıcılaşmasın).
    path = _write_cfg(tmp_path)
    p = Pipeline.__new__(Pipeline)
    p.config = Config(path)
    for bad in ({"export_dir": "/tmp/x"}, {"model": "../evil.pt"}):
        with pytest.raises(ValueError):
            p.apply_config(bad)
    assert path.read_text(encoding="utf-8") == SAMPLE
