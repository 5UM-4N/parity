# Build context: targets/realworld/old (run scripts/fetch-target.sh first)
FROM node:22-slim
RUN apt-get update && apt-get install -y --no-install-recommends openssl && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY package*.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npx prisma generate \
 && npx esbuild src/main.ts --bundle --platform=node --outfile=dist/main.js --packages=external
ENV PORT=3101
EXPOSE 3101
CMD ["node", "dist/main.js"]
