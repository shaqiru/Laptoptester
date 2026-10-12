"""Paket aplikasi FixNow Diagnostics."""
import logging

# Praktik pustaka standar: tanpa handler bawaan agar log tidak bocor ke stderr; main() memasang handler berkas.
logging.getLogger("fixnow").addHandler(logging.NullHandler())
