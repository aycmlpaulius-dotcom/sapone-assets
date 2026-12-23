#!/bin/sh
# Sudeda žaidimo kodą į game/app.js. Reikia: npm i three@0.188 n8ao esbuild
cd "$(dirname "$0")/.." && NODE_PATH="${NODE_PATH:-./node_modules}" "${ESBUILD:-npx esbuild}" game/src/main.js --bundle --format=esm --minify --outfile=game/app.js "$@"
