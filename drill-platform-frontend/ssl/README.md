# TLS 证书

`server.key` 是私钥，不入库（已被 `.gitignore` 忽略）。克隆仓库后先生成一对自签名证书再构建前端镜像：

```sh
cd drill-platform-frontend/ssl
openssl req -x509 -nodes -days 3650 -newkey rsa:2048 \
  -keyout server.key -out server.crt \
  -subj "/CN=zrxx-drill-box"
```

生产/现场部署请换成正式签发的证书：把 `fullchain.pem` 与 `privkey.pem` 分别放成
`server.crt` 和 `server.key` 即可，`nginx.conf` 里的路径不用改。
