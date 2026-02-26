"""UI helper widgets.

Python 3.13 + ttkbootstrap can cause tkcalendar's DateEntry to misbehave.
Also, in some environments tkcalendar.Calendar() may raise during creation,
leaving an empty popup.

This module provides make_date_entry(): an Entry + 📅 button.
The 📅 button opens a popup where the user can pick a date.
- First we try tkcalendar.Calendar (patched for ttkbootstrap compatibility)
- If that fails, we fall back to simple Spinbox (YYYY/MM/DD)

The selected date is written back to the bound StringVar as yyyy-mm-dd.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from tkinter import messagebox
from datetime import date

# ---------------------------------------------------------------------
# tkcalendar compatibility patch (for ttkbootstrap + Python 3.13)
# ---------------------------------------------------------------------
try:
    import tkcalendar as tkc

    class Calendar(tkc.Calendar):
        # ttkbootstrap sometimes expects _properties
        _properties = getattr(tkc.Calendar, "_properties", {"style": None})

except Exception:  # pragma: no cover
    Calendar = None


# ---------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------

def _iso(y: int, m: int, d: int) -> str:
    try:
        return date(y, m, d).isoformat()
    except Exception:
        return date.today().isoformat()


# ---------------------------------------------------------------------
# Main factory
# ---------------------------------------------------------------------

def make_date_entry(parent: tk.Widget, var: tk.StringVar, width: int = 12) -> ttk.Frame:
    """Create a reliable date picker (Entry + calendar popup button)."""

    frame = ttk.Frame(parent)

    entry = ttk.Entry(frame, textvariable=var, width=width)
    entry.pack(side="left")

    def open_popup():
        top = tk.Toplevel(frame)
        top.title("日付選択")
        top.transient(frame.winfo_toplevel())
        top.grab_set()

        try:
            init = date.fromisoformat(var.get().strip())
        except Exception:
            init = date.today()

        body = ttk.Frame(top)
        body.pack(padx=10, pady=10)

        def set_and_close(val: str):
            var.set(val)
            top.destroy()

        # -------------------------------------------------------------
        # Try Calendar widget
        # -------------------------------------------------------------
        cal = None
        if Calendar is not None:
            try:
                # Some ttkbootstrap themes make tkcalendar's internal header
                # (month/year + arrows) unreadable. We always provide our own
                # external header controls (year/month + prev/next).
                hdr = ttk.Frame(body)
                hdr.pack(fill="x", pady=(0, 6))

                y_var_hdr = tk.IntVar(value=init.year)
                m_var_hdr = tk.IntVar(value=init.month)

                def _goto(yy: int, mm: int):
                    # clamp
                    if mm < 1:
                        yy -= 1
                        mm = 12
                    elif mm > 12:
                        yy += 1
                        mm = 1
                    y_var_hdr.set(yy)
                    m_var_hdr.set(mm)
                    try:
                        target = date(yy, mm, 1)
                        # ensure calendar shows the target month
                        cal.selection_set(target)
                        cal.see(target)
                    except Exception:
                        # last resort: try config keys
                        try:
                            cal.configure(year=yy, month=mm)
                        except Exception:
                            pass

                def _prev():
                    _goto(int(y_var_hdr.get()), int(m_var_hdr.get()) - 1)

                def _next():
                    _goto(int(y_var_hdr.get()), int(m_var_hdr.get()) + 1)

                ttk.Button(hdr, text="◀", width=3, command=_prev).pack(side="left")
                ttk.Label(hdr, text="年").pack(side="left", padx=(8, 2))
                tk.Spinbox(hdr, from_=2000, to=2100, width=6, textvariable=y_var_hdr,
                           command=lambda: _goto(int(y_var_hdr.get()), int(m_var_hdr.get()))).pack(side="left")
                ttk.Label(hdr, text="月").pack(side="left", padx=(8, 2))
                tk.Spinbox(hdr, from_=1, to=12, width=4, textvariable=m_var_hdr,
                           command=lambda: _goto(int(y_var_hdr.get()), int(m_var_hdr.get()))).pack(side="left")
                ttk.Button(hdr, text="▶", width=3, command=_next).pack(side="left", padx=(8, 0))

                cal = Calendar(
                    body,
                    selectmode="day",
                    year=init.year,
                    month=init.month,
                    day=init.day,
                    date_pattern="yyyy-mm-dd",
                )
                cal.pack()

                # Force readable colors (some themes set header fg==bg).
                try:
                    st = ttk.Style(top)
                    fg = st.lookup("TLabel", "foreground") or "black"
                    bg = st.lookup("TFrame", "background") or "white"
                    sel_bg = (
                        st.lookup("primary.TButton", "background")
                        or st.lookup("TButton", "background")
                        or "#2b78ff"
                    )
                    cal.configure(
                        background=bg,
                        foreground=fg,
                        headersbackground=bg,
                        headersforeground=fg,
                        normalbackground=bg,
                        normalforeground=fg,
                        weekendbackground=bg,
                        weekendforeground=fg,
                        othermonthbackground=bg,
                        othermonthforeground=fg,
                        selectbackground=sel_bg,
                        selectforeground=fg,
                    )
                except Exception:
                    pass

                # Initialize view
                _goto(init.year, init.month)

            except Exception as e:
                cal = None
                print("[WARN] tkcalendar.Calendar failed:", e)

        # -------------------------------------------------------------
        # Fallback: Spinboxes
        # -------------------------------------------------------------
        if cal is None:
            ttk.Label(
                body,
                text="カレンダー表示に失敗したため、日付を選択してください",
            ).pack(pady=(0, 8))

            row = ttk.Frame(body)
            row.pack()

            y_var = tk.IntVar(value=init.year)
            m_var = tk.IntVar(value=init.month)
            d_var = tk.IntVar(value=init.day)

            ttk.Label(row, text="年").pack(side="left")
            tk.Spinbox(row, from_=2000, to=2100, width=6, textvariable=y_var).pack(
                side="left", padx=3
            )
            ttk.Label(row, text="月").pack(side="left")
            tk.Spinbox(row, from_=1, to=12, width=4, textvariable=m_var).pack(
                side="left", padx=3
            )
            ttk.Label(row, text="日").pack(side="left")
            tk.Spinbox(row, from_=1, to=31, width=4, textvariable=d_var).pack(
                side="left", padx=3
            )

        btns = ttk.Frame(top)
        btns.pack(pady=(0, 10))

        def ok():
            if cal is not None:
                try:
                    v = cal.get_date()
                    set_and_close(v if isinstance(v, str) else v.isoformat())
                    return
                except Exception as e:
                    messagebox.showerror("エラー", f"日付を取得できません: {e}")
                    return

            # spinbox fallback
            try:
                set_and_close(_iso(int(y_var.get()), int(m_var.get()), int(d_var.get())))
            except Exception:
                set_and_close(date.today().isoformat())

        ttk.Button(btns, text="OK", command=ok).pack(side="left", padx=5)
        ttk.Button(btns, text="キャンセル", command=top.destroy).pack(side="left", padx=5)

        top.update_idletasks()
        x = frame.winfo_rootx() + 20
        y = frame.winfo_rooty() + 20
        top.geometry(f"+{x}+{y}")

    ttk.Button(frame, text="📅", width=3, command=open_popup).pack(
        side="left", padx=(6, 0)
    )
    entry.bind("<Control-l>", lambda e: open_popup())

    return frame
