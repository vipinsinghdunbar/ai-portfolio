#!/usr/bin/env bash
# Fetch the pinned validation artefacts used by the F0-S1 spike into $1 (default: .artefacts).
set -euo pipefail
DEST=${1:-.artefacts}
mkdir -p "$DEST"
BIS_COMMIT=35f81dfd97a01043af84e4c546686fd6ff824877   # OpenPEPPOL/peppol-bis-invoice-3
CEN_COMMIT=b17b2695e5e3e021945c38658326b78a76f80f84   # ConnectingEurope/eInvoicing-EN16931
SCHXSLT_VERSION=1.10.1
SCHXSLT_SHA1=daae9060a2b18b845fd15dfc1f238f9b68784d9b

fetch_repo () { # url dir commit
  git init -q "$2" && git -C "$2" remote add origin "$1" 2>/dev/null || true
  git -C "$2" fetch -q --depth 1 origin "$3" && git -C "$2" checkout -q FETCH_HEAD
}
fetch_repo https://github.com/OpenPEPPOL/peppol-bis-invoice-3 "$DEST/bis" "$BIS_COMMIT"
fetch_repo https://github.com/ConnectingEurope/eInvoicing-EN16931 "$DEST/cen" "$CEN_COMMIT"

JAR="$DEST/schxslt-$SCHXSLT_VERSION.jar"
curl -fsSL -o "$JAR" \
  "https://repo1.maven.org/maven2/name/dmaus/schxslt/schxslt/$SCHXSLT_VERSION/schxslt-$SCHXSLT_VERSION.jar"
echo "$SCHXSLT_SHA1  $JAR" | sha1sum -c -
mkdir -p "$DEST/schxslt" && unzip -q -o "$JAR" -d "$DEST/schxslt"
