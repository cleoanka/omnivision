# Changelog

Bu projedeki dikkate değer tüm değişiklikler bu dosyada belgelenir.
Format [Keep a Changelog](https://keepachangelog.com/) esaslıdır ve proje
[Semantic Versioning](https://semver.org/) kullanır.

## [Unreleased]

### Added
- **YOLO26** varsayılan model (NMS-free, end-to-end inference).
- **Pose tahmini** — YOLO26-pose modelleriyle COCO-17 iskelet görselleştirme.
- **Segmentasyon** — YOLO26-seg modelleriyle yarı saydam maske overlay.
- Model seçicide pose/seg varyantları.
- Docker / docker-compose desteği (Linux/CPU/CUDA dağıtımı).
- `Makefile` geliştirme kısayolları.
- GitHub Actions CI (ruff + py_compile + pytest).
- pre-commit konfigürasyonu, issue/PR şablonları, CONTRIBUTING rehberi.

### Changed
- Sunucu varsayılan olarak yalnız `127.0.0.1`'i dinler (önceden `0.0.0.0`).
  LAN erişimi için `server.host: 0.0.0.0` veya `OMNIVISION_HOST=0.0.0.0`;
  Docker imajı bunu kendisi ayarlar.
- CORS artık `*` değil; varsayılan yalnız `http://localhost:<port>` ve
  `http://127.0.0.1:<port>` (`server.cors_origins` ile genişletilebilir).

### Fixed
- `/api/config` yalnız runtime anahtarlarını kabul eder (`server`,
  `export_dir` reddedilir); `model` yalnız düz `.pt` dosya adı olabilir.
- API gövdelerinde koordinat (0..1), eşik ve export alanları doğrulanır;
  geçersiz istekler 400/422 döner.
- Line crossing modülü 3 sn'dir görünmeyen track'leri unutur (bellek sızıntısı).

## [0.1.0]

### Added
- macOS gerçek zamanlı çok modlu CV vision workstation ilk sürümü.
- Object detection, ByteTrack, zone analizi, hız tahmini, crowd heatmap,
  dwell time, line crossing, anomaly tespiti.
- Canlı dashboard, video kaydı, snapshot, log export.
- iPhone Continuity Camera desteği.
