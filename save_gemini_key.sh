#!/bin/bash
# Saves the Gemini key from the clipboard into .env.local. Never prints the key.
cd "$(dirname "$0")" || exit 1
key="$(pbpaste | tr -d '[:space:]')"
if [ "${#key}" -lt 30 ] || [ "${#key}" -gt 80 ]; then
  echo "That does not look like a key (length ${#key}). Copy the key in AI Studio and run this again."
  exit 1
fi
grep -v '^GEMINI_API_KEY=' .env.local > .env.local.tmp
printf 'GEMINI_API_KEY=%s\n' "$key" >> .env.local.tmp
mv .env.local.tmp .env.local
printf '' | pbcopy
echo "Gemini key saved (length ${#key}). Clipboard cleared."
