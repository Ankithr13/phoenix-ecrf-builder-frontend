# eCRF web frontend: build the static site, then serve it with nginx.
# Railway: Root Directory = ecrf-prototype/frontend. Set VITE_API_BASE_URL
# on the service (it is read at build time, so redeploy after changing it).

FROM node:20-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
ARG VITE_API_BASE_URL=""
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
RUN npm run build

FROM nginx:1.27-alpine
# The nginx image fills ${PORT} in templates at start-up; Railway sets PORT.
ENV PORT=8080
COPY deploy/nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
