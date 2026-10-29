#!/bin/bash
set -e

# ================================
# 🚀 Setup del nodo BFA local
# ================================

# Colores
GREEN="\033[1;32m"
YELLOW="\033[1;33m"
RED="\033[1;31m"
NC="\033[0m"

echo -e "${GREEN}🚀 Iniciando configuración del nodo BFA local...${NC}"

# 1️⃣ Instalar dependencias básicas
apt-get update -y && apt-get install -y git curl build-essential software-properties-common

# 2️⃣ Instalar Go si no está
if ! command -v go &> /dev/null; then
  echo -e "${YELLOW}🔧 Instalando Go...${NC}"
  add-apt-repository -y ppa:longsleep/golang-backports
  apt-get update -y && apt-get install -y golang-go
fi

# 3️⃣ Clonar y compilar Geth si no existe
if [ ! -f "/usr/local/bin/geth" ]; then
  echo -e "${YELLOW}📦 Clonando y compilando go-ethereum...${NC}"
  cd /nucleo
  if [ ! -d "go-ethereum" ]; then
    git clone https://github.com/ethereum/go-ethereum.git
  fi
  cd go-ethereum
  make geth
  cp build/bin/geth /usr/local/bin/
fi

# 4️⃣ Verificar existencia de genesis.json
if [ ! -f "/nucleo/network/genesis.json" ]; then
  echo -e "${RED}❌ ERROR: No se encontró /nucleo/network/genesis.json${NC}"
  echo -e "${RED}👉 Asegurate de montarlo correctamente desde el host.${NC}"
  exit 1
fi

# 5️⃣ Inicializar la red (solo si no existe)
if [ ! -d "/nucleo/network/geth" ]; then
  echo -e "${GREEN}🧱 Inicializando red con genesis.json...${NC}"
  geth --datadir /nucleo/network init /nucleo/network/genesis.json
fi

# 6️⃣ Verificar keystore
if [ ! -d "/nucleo/network/keystore" ]; then
  echo -e "${RED}⚠️ No se encontró el directorio keystore en /nucleo/network${NC}"
  echo -e "${YELLOW}📁 Crealo y copiá tu archivo UTC--...--9597A10a33Cf9a30A46Eb01E63Ab1488B25505A3${NC}"
  mkdir -p /nucleo/network/keystore
fi

# 7️⃣ Desbloquear cuenta y lanzar nodo
#
# La clave del keystore y la direccion salen del entorno, no del script. Estaban
# escritas aca, y este repositorio es publico: la clave quedaba a la vista de
# cualquiera que lo abriera. Se piden como variables y el script se niega a
# arrancar si faltan, en vez de arrancar con una clave conocida.
: "${KEYSTORE_PASSWORD:?Definí KEYSTORE_PASSWORD con la clave del keystore}"
CUENTA_BFA="${ADDRESS_BFA:-0x9597A10a33Cf9a30A46Eb01E63Ab1488B25505A3}"

echo -e "${GREEN}🔓 Desbloqueando cuenta ${CUENTA_BFA}...${NC}"

# printf y no echo: echo agrega un salto de linea que pasa a formar parte de la
# clave. Y un proceso sustituido, no un archivo, para no dejarla en disco.
exec geth --datadir /nucleo/network \
  --networkid 47525974938 \
  --http --http.addr 0.0.0.0 --http.port 8545 \
  --http.api eth,net,web3,txpool \
  --http.corsdomain="*" --http.vhosts="*" \
  --unlock "$CUENTA_BFA" \
  --password <(printf '%s' "$KEYSTORE_PASSWORD") \
  --verbosity 3