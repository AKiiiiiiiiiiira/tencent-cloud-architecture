FROM mirror.ccs.tencentyun.com/library/python:3.13-slim
RUN pip install --no-cache-dir -i https://mirrors.cloud.tencent.com/pypi/simple "psycopg[binary]==3.3.2" beautifulsoup4==4.14.3 ctranslate2==4.9.3 sentencepiece==0.2.3 tzdata && python -c "import psycopg,bs4,ctranslate2,sentencepiece"
WORKDIR /app
COPY collect.py index.html status.html fields.py briefing.py retry_http.py quality.py ./
COPY tests/ tests/
RUN python -m py_compile *.py && python -m unittest discover -s tests
USER 995:982
CMD ["sh","-ec","cp index.html /var/lib/archbrief/public/index.tmp && mv /var/lib/archbrief/public/index.tmp /var/lib/archbrief/public/index.html && cp status.html /var/lib/archbrief/private/status.tmp && mv /var/lib/archbrief/private/status.tmp /var/lib/archbrief/private/status.html && exec sleep infinity"]
