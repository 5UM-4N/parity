FROM node:22-slim AS build
WORKDIR /app
COPY dashboard/package*.json ./
RUN npm ci --no-audit --no-fund
COPY dashboard/ ./
RUN npm run build

FROM node:22-slim
WORKDIR /app
COPY --from=build /app ./
ENV PARITY_API=http://api:8077
EXPOSE 3200
CMD ["npm", "start"]
