# Frontend MyBar — arquivos estáticos servidos pelo Nginx, com proxy de /api para o backend.
FROM nginx:1.27-alpine

RUN rm -f /etc/nginx/conf.d/default.conf
COPY nginx.conf /etc/nginx/conf.d/mybar.conf

COPY index.html /usr/share/nginx/html/
COPY pages /usr/share/nginx/html/pages
COPY assets /usr/share/nginx/html/assets
COPY vendor /usr/share/nginx/html/vendor

EXPOSE 80
HEALTHCHECK --interval=15s --timeout=3s --retries=3 CMD wget -qO- http://127.0.0.1/index.html >/dev/null || exit 1
