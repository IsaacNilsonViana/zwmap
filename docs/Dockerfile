FROM nginx:alpine

# Remove default nginx static files and copy only the static LP
RUN rm -rf /usr/share/nginx/html/*
COPY index.html styles.css app.js /usr/share/nginx/html/
COPY assets /usr/share/nginx/html/assets

EXPOSE 80
