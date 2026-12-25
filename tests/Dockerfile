ARG TOOLCHAIN
FROM ${TOOLCHAIN}
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/chromium
WORKDIR /work
RUN apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    ninja-build libocct-data-exchange-dev && apt-get clean
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts && node_modules/.bin/playwright install --with-deps chromium --only-shell
