# 두 단계 빌드: node로 화면을 빌드하고, 실행 이미지에는 nginx와 빌드 결과(dist)만 둔다.
# nginx.conf가 화면을 내주고 /api를 backend로 넘긴다.
FROM node:24-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY index.html vite.config.js ./
COPY src ./src
COPY public ./public
RUN npm run build

FROM nginx:1.29-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
