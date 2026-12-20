# Running Studio

## Local installation

Use the Windows launcher in the project root. For manual setup see README.md. Studio runs through Waitress on the loopback interface. Opening the page on the same laptop keeps the diary local. The first model download requires an internet connection. The optional cloud APIs require their own credentials.

Use these process environment variables if necessary.

| Variable | Meaning |
| --- | --- |
| NT_PORT | Local HTTP port, default 8501 |
| NT_NO_BROWSER | Set to 1 to suppress browser auto-open |
| NUTRITRACK_DB | SQLite file path, default data/nutritrack.db |
| NUTRITRACK_SECRET | Optional private random session signing key. Without this, restarting the server signs users out. |
| NT_HTTPS | Set to 1 only when serving over HTTPS so cookies require HTTPS. |

Keys and local model directories can be specified in .env. FOOD_MODEL_PATH points to a Food-101 ViT folder with a safetensors checkpoint. EMBEDDING_MODEL_PATH points to the MiniLM sentence-transformers directory. CLIP_MODEL_PATH should contain tokenizer.json and the files onnx/text_model_quantized.onnx and onnx/vision_model_quantized.onnx from Xenova/clip-vit-base-patch32. Leaving these settings empty uses the normal model cache.

## Optional local Docker run

From the NutriTrack folder with Docker installed, use

```sh
docker build -t nutritrack-studio .
docker run --rm -p 127.0.0.1:8501:8501 -v nutritrack_storage:/storage nutritrack-studio
```

Open http://127.0.0.1:8501. The named volume holds the database and model cache. If required, pass a private env file at runtime with --env-file .env before the image name. The container serves Studio. It omits legacy UI dependencies.

## Boundaries

Designed for one trusted local installation. Keep this build off the public internet. A public service would require access controls, request limits, managed secrets, encrypted transport, backup and retention controls, monitoring and a privacy review. Back up the database with the app stopped. Use a separate copy for demonstrations. Delete demo data by signing out of the demo account.


## Building releases

Run `python -m pytest -q` and `python scripts/build_release.py` in the project directory. The release script packages source code, static assets, starter data, documentation and setup files. Keep private records out of these directories. The release omits the live database, backups, environment file and model weights. The GitHub Actions workflow runs tests and uploads an archive to the workflow on push, pull request or manual dispatch. Manual dispatch also builds and smoke-tests a short-lived container. It does not publish an image or deploy a live site.

Keep one server process because scan jobs live in memory. The timing log uses JSON events and each API response carries a Server-Timing header. Queued scans stop on restart. Use the backup command documented in the README before moving data. The image includes the backup script at /app/scripts/diary_backup.py.
