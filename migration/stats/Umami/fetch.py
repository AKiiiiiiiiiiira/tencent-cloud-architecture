from pathlib import Path
exec((Path('../../coolify/fetch-images.py')).read_text().split('with concurrent.futures.ThreadPoolExecutor(3)')[0])
pull('ghcr.io','umami-software/umami','3.5.1')