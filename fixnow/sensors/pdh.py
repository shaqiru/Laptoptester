"""Akses counter PDH yang tidak bergantung bahasa Windows."""
import win32pdh


def add_counter(query, path):
    """Tambahkan counter PDH dengan nama bahasa Inggris, apa pun bahasa Windows-nya.

    `AddCounter` mencocokkan nama sesuai bahasa tampilan (di Windows berbahasa Indonesia atau Jerman
    jalur seperti `\\Processor Information(_Total)\\% Processor Performance` tidak ditemukan).
    `AddEnglishCounter` menerjemahkannya sendiri. `AddCounter` hanya dipakai bila fungsi itu tidak
    ada pada pywin32 yang terpasang.
    """
    add_english = getattr(win32pdh, "AddEnglishCounter", None)
    if add_english is not None:
        return add_english(query, path)
    return win32pdh.AddCounter(query, path)
