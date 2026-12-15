if ($request_method != POST) { return 405; }
if ($args != "") { return 400; }
if ($http_origin != "http://studio.example.com") { return 403; }
client_max_body_size 1k;
access_log off;
proxy_pass_request_headers off;
proxy_set_header Content-Type application/json;
proxy_set_header User-Agent $http_user_agent;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $remote_addr;
proxy_set_header Host 127.0.0.1:18083;
proxy_pass http://127.0.0.1:18083/api/send;
proxy_connect_timeout 2s;
proxy_read_timeout 5s;