FROM mirror.ccs.tencentyun.com/library/python:3.13-slim
WORKDIR /app
COPY server.py index.html style.css app.js ./
USER 65534:65534
CMD ["python","-B","server.py"]
