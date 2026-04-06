FROM node:22-alpine AS build

WORKDIR /app
COPY package.json tsconfig.json tsconfig.app.json vite.config.ts index.html ./
COPY src ./src
RUN npm install && npm run build

FROM node:22-alpine
WORKDIR /app
RUN npm install -g serve
COPY --from=build /app/dist ./dist
EXPOSE 4173
CMD ["serve", "-s", "dist", "-l", "4173"]
