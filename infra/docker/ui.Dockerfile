FROM node:20-alpine AS build

WORKDIR /workspace
COPY package.json package-lock.json tsconfig.base.json angular.json /workspace/
RUN npm ci --no-audit --no-fund

COPY apps/ui /workspace/apps/ui
COPY libs/contracts /workspace/libs/contracts
COPY libs/ui-shared /workspace/libs/ui-shared
RUN npm run ui:build

FROM nginx:1.27-alpine
COPY --from=build /workspace/dist/apps/ui/browser /usr/share/nginx/html
COPY infra/docker/nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
