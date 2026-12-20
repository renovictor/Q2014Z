"""Quantum EVC Tlog Viewer | desktop GUI (Python 3.10+).
Install: python -m pip install matplotlib
Run:     python Quantum_EVC_Tlog_Viewer.py
Test:    python Quantum_EVC_Tlog_Viewer.py --self-test "261220 rc175C.txt"
"""
from __future__ import annotations
import argparse
import csv
import math
from pathlib import Path

# Fields in the HF PS1 whitespace-delimited telemetry row (0-based).
# These positions were verified against the Quantum EVC sample header.
FIELDS = {
    'Pfwd': (11, 'Forward power (W)', '#36bffa'),
    'Pref': (12, 'Reflected power (W)', '#fb7185'),
    'Gamma': (13, 'Gamma', '#a78bfa'),
    'Rs': (14, 'Rs (ohm)', '#f59e0b'),
    'Xs': (15, 'Xs (ohm)', '#f97316'),
    'C1': (17, 'C1 (%)', '#22d3ee'),
    'C2': (19, 'C2 (%)', '#fb923c'),
    'RL': (20, 'RL (ohm)', '#34d399'),
    'XL': (21, 'XL (ohm)', '#fbbf24'),
    'HVDC': (26, 'HVDC (V)', '#a3e635'),
    'Vpp': (27, 'Vpp (V)', '#c084fc'),
    'Vcap': (28, 'Vcap (V)', '#2dd4bf'),
    'VcAvg': (29, 'VcAvg (V)', '#f472b6'),
    'cIout': (30, 'cIout', '#60a5fa'),
    'cPout': (31, 'cPout', '#e879f9'),
    'DCBias': (32, 'DC Bias (V)', '#f472b6'),
}
DEFAULT = ('Pfwd', 'RL', 'XL', 'DCBias')


def read_tlog(path: str | Path):
    """Read HF PS1 only. Time syntax: seconds,milliseconds (e.g. 152003,007.66)."""
    records = []
    with open(path, 'r', encoding='utf-8', errors='replace') as fh:
        for line in fh:
            if not line.startswith('HF PS1'): continue
            s = line.split()
            if len(s) < 33: continue
            try:
                sec, ms = s[2].split(',', 1)
                t = int(sec) + float(ms) / 1000.0
                record = {'timestamp': s[2], 'time_s': t, 'state': s[3]}
                record.update({key: float(s[pos]) for key, (pos, _, _) in FIELDS.items()})
                records.append(record)
            except (ValueError, IndexError):
                continue
    if not records:
        raise ValueError('No valid HF PS1 telemetry records found in this file.')
    return records


def select_last_points(rows, power_threshold=20.0, gap_threshold=0.5):
    """Keep last RF-powered row immediately preceding a >=gap_threshold gap.

    The final row is intentionally excluded: no following timestamp proves a gap.
    This reproduces Victor's timestamp anchors and 476 points in the sample.
    """
    return [row for row, nxt in zip(rows, rows[1:])
            if row['Pfwd'] >= power_threshold
            and (nxt['time_s'] - row['time_s']) >= gap_threshold]


def export_csv(path, selected):
    if not selected: raise ValueError('There are no selected records to export.')
    with open(path, 'w', newline='', encoding='utf-8-sig') as fh:
        writer = csv.DictWriter(fh, fieldnames=list(selected[0]))
        writer.writeheader()
        writer.writerows(selected)


def parse_display_ranges(entries):
    """Parse optional start/end pairs in minutes; empty pairs are ignored."""
    ranges = []
    for start_text, end_text in entries:
        start_text, end_text = start_text.strip(), end_text.strip()
        if not start_text and not end_text:
            continue
        try:
            start, end = float(start_text), float(end_text)
        except ValueError:
            raise ValueError('Enter both start and end as numbers for each range.') from None
        if not (math.isfinite(start) and math.isfinite(end) and 0 <= start < end):
            raise ValueError('Each range must have finite values with 0 <= start < end.')
        ranges.append((start, end))
    return ranges


def parse_y_ranges(entries):
    """Parse optional per-signal minimum/maximum pairs."""
    ranges = {}
    for key, (min_text, max_text) in entries.items():
        min_text, max_text = min_text.strip(), max_text.strip()
        if not min_text and not max_text:
            continue
        try:
            minimum, maximum = float(min_text), float(max_text)
        except ValueError:
            raise ValueError(f'{FIELDS[key][1]}: enter both minimum and maximum as numbers.') from None
        if not (math.isfinite(minimum) and math.isfinite(maximum) and minimum < maximum):
            raise ValueError(f'{FIELDS[key][1]}: limits must be finite and minimum must be less than maximum.')
        ranges[key] = (minimum, maximum)
    return ranges


def format_chart_title(path, custom_title):
    filename = Path(path).name
    custom_title = custom_title.strip()
    return f'{filename} - {custom_title}' if custom_title else filename


def build_figure(rows, selected, keys, title, display_ranges=None, y_ranges=None):
    from matplotlib.figure import Figure
    if not keys: raise ValueError('Select at least one signal.')
    ranges = display_ranges or [None]
    fig = Figure(figsize=(11.5, max(4, 2.15 * len(keys) + 1.2)), dpi=110,
                 facecolor='#0c1426')
    axes = fig.subplots(len(keys), len(ranges), sharex='col', sharey='row', squeeze=False)
    x = [(r['time_s'] - rows[0]['time_s']) / 60 for r in selected]
    for row_index, key in enumerate(keys):
        _, label, color = FIELDS[key]
        for col_index, time_range in enumerate(ranges):
            ax = axes[row_index, col_index]
            ax.set_facecolor('#15233a')
            ax.scatter(x, [r[key] for r in selected], s=14, color=color, alpha=.90,
                       edgecolors='none')
            if y_ranges and key in y_ranges:
                ax.set_ylim(*y_ranges[key])
            if time_range is not None:
                ax.set_xlim(*time_range)
                if row_index == 0:
                    ax.set_title(f'{time_range[0]:g} - {time_range[1]:g} min', color='#e2e8f0')
            if col_index == 0:
                ax.set_ylabel(label, color='#e2e8f0', fontsize=10)
            if row_index == len(keys) - 1:
                ax.set_xlabel('Elapsed time (min)', color='#e2e8f0')
            ax.tick_params(colors='#cbd5e1', labelsize=9)
            ax.grid(color='#475569', alpha=.28)
            for spine in ax.spines.values(): spine.set_color('#334155')
    fig.suptitle(title, fontsize=15, fontweight='bold', color='#f8fafc', y=.99)
    fig.subplots_adjust(left=.12, right=.97, top=.91 if display_ranges else .94,
                        bottom=.075, hspace=.25, wspace=.12)
    return fig


def launch_gui():
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk

    BG, PANEL, CARD, TEXT, MUTED = '#0c1426', '#14243b', '#1b3150', '#f1f5f9', '#a8bbd4'
    root = tk.Tk()
    root.title('Quantum EVC | Tlog Explorer')
    root.geometry('1280x820')
    root.minsize(940, 620)
    root.configure(bg=BG)
    style = ttk.Style(root)
    style.theme_use('clam')
    style.configure('Accent.TButton', padding=9, background='#06b6d4', foreground='#061426', font=('Segoe UI', 10, 'bold'))
    style.map('Accent.TButton', background=[('active', '#67e8f9')])
    style.configure('Tool.TButton', padding=8, background=CARD, foreground=TEXT)
    style.map('Tool.TButton', background=[('active', '#365679')])
    style.configure('Dark.TCheckbutton', background=PANEL, foreground=TEXT, font=('Segoe UI', 10))
    style.map('Dark.TCheckbutton', background=[('active', PANEL)])
    style.configure('Dark.TEntry', fieldbackground='#eef6ff', foreground='#101828')

    app = {'rows': [], 'selected': [], 'path': None, 'fig': None, 'canvas': None, 'toolbar': None}
    tk.Label(root, text='◈  QUANTUM EVC  /  TLOG EXPLORER', bg=BG, fg='#67e8f9',
             font=('Segoe UI', 19, 'bold')).pack(anchor='w', padx=20, pady=(15, 0))
    tk.Label(root, text='Last RF-powered sample before each telemetry gap  •  scatter charts  •  no averaging',
             bg=BG, fg=MUTED, font=('Segoe UI', 10)).pack(anchor='w', padx=22, pady=(0, 12))
    ttk.Button(root, text='Exit', style='Tool.TButton', command=root.destroy).place(
        relx=1.0, x=-20, y=15, anchor='ne')
    body = tk.Frame(root, bg=BG)
    body.pack(fill='both', expand=True, padx=16, pady=(0, 12))
    side_outer = tk.Frame(body, bg=PANEL, width=270)
    side_outer.pack(side='left', fill='y', padx=(0, 12))
    side_outer.pack_propagate(False)
    side_canvas = tk.Canvas(side_outer, bg=PANEL, highlightthickness=0, width=250)
    side_scroll = ttk.Scrollbar(side_outer, orient='vertical', command=side_canvas.yview)
    side_canvas.configure(yscrollcommand=side_scroll.set)
    side_scroll.pack(side='right', fill='y')
    side_canvas.pack(side='left', fill='both', expand=True)
    side = tk.Frame(side_canvas, bg=PANEL)
    side_canvas.create_window((0, 0), window=side, anchor='nw')
    side.bind('<Configure>', lambda event: side_canvas.configure(scrollregion=side_canvas.bbox('all')))
    plot_area = tk.Frame(body, bg=PANEL)
    plot_area.pack(side='left', fill='both', expand=True)
    file_label = tk.StringVar(value='No file selected')
    status = tk.StringVar(value='Choose a Tlog file to begin.')
    title_var = tk.StringVar()
    threshold_var = tk.StringVar(value='20')
    gap_var = tk.StringVar(value='0.5')
    range_vars = [(tk.StringVar(), tk.StringVar()) for _ in range(3)]
    selected_vars = {key: tk.BooleanVar(value=key in DEFAULT) for key in FIELDS}
    y_range_vars = {key: (tk.StringVar(), tk.StringVar()) for key in FIELDS}

    def section(text):
        tk.Label(side, text=text, bg=PANEL, fg='#67e8f9', font=('Segoe UI', 11, 'bold')).pack(anchor='w', padx=15, pady=(16, 7))

    def update_plot():
        if not app['rows']: return
        try:
            pwr = float(threshold_var.get())
            gap = float(gap_var.get())
            if not (0 <= pwr <= 1e8 and 0 < gap <= 1e6): raise ValueError
        except ValueError:
            messagebox.showerror('Invalid thresholds', 'Enter Pfwd >= 0 and gap > 0 as finite numbers.')
            return
        try:
            display_ranges = parse_display_ranges(
                [(start.get(), end.get()) for start, end in range_vars])
        except ValueError as exc:
            messagebox.showerror('Invalid time range', str(exc))
            return
        keys = [key for key, var in selected_vars.items() if var.get()]
        if not keys:
            status.set('Select at least one signal to plot.')
            return
        try:
            y_ranges = parse_y_ranges({
                key: (y_range_vars[key][0].get(), y_range_vars[key][1].get())
                for key in keys
            })
        except ValueError as exc:
            messagebox.showerror('Invalid Y-axis range', str(exc))
            return
        selected = select_last_points(app['rows'], pwr, gap)
        app['selected'] = selected
        if not selected:
            status.set('No samples match the current thresholds.')
            return
        if app['fig']:
            app['fig'].clear()
        if app['canvas']:
            app['canvas'].get_tk_widget().destroy()
            app['toolbar'].destroy()
            app['canvas'] = None
        title = format_chart_title(app['path'], title_var.get())
        fig = build_figure(app['rows'], selected, keys, title, display_ranges, y_ranges)
        app['fig'] = fig
        placeholder.pack_forget()
        canvas = FigureCanvasTkAgg(fig, master=plot_area)
        canvas.draw()
        canvas.get_tk_widget().pack(fill='both', expand=True)
        toolbar = NavigationToolbar2Tk(canvas, plot_area, pack_toolbar=False)
        toolbar.update()
        toolbar.pack(fill='x')
        app['canvas'], app['toolbar'] = canvas, toolbar
        first = ', '.join(r['timestamp'] for r in selected[:2])
        status.set(f'{len(app["rows"]):,} HF rows  |  {len(selected):,} selected  |  first: {first}')

    def update_title(*_):
        if app['fig'] and app['canvas']:
            app['fig'].suptitle(format_chart_title(app['path'], title_var.get()))
            app['canvas'].draw_idle()

    title_var.trace_add('write', update_title)

    def open_file():
        path = filedialog.askopenfilename(title='Select Quantum EVC Tlog',
                                          filetypes=[('Tlog / text files', '*.txt *.tlog *.log'), ('All files', '*.*')])
        if not path: return
        try: rows = read_tlog(path)
        except Exception as exc:
            messagebox.showerror('Unable to read Tlog', str(exc)); return
        app['rows'], app['path'] = rows, path
        file_label.set(Path(path).name)
        update_plot()

    def export_image():
        if app['fig'] is None:
            messagebox.showinfo('No plot', 'Load a file and plot at least one signal first.'); return
        path = filedialog.asksaveasfilename(defaultextension='.png', filetypes=[('PNG', '*.png')],
                                             initialfile=Path(app['path']).stem + '_last_points.png')
        if path:
            app['fig'].savefig(path, dpi=200, facecolor=app['fig'].get_facecolor())
            status.set('PNG saved: ' + path)

    def export_data():
        if not app['selected']:
            messagebox.showinfo('No data', 'Load and plot a Tlog first.'); return
        path = filedialog.asksaveasfilename(defaultextension='.csv', filetypes=[('CSV', '*.csv')],
                                             initialfile=Path(app['path']).stem + '_last_points.csv')
        if path:
            export_csv(path, app['selected'])
            status.set('CSV saved: ' + path)

    section('01  LOAD DATA')
    ttk.Button(side, text='📂  Browse Tlog...', style='Accent.TButton', command=open_file).pack(fill='x', padx=15)
    tk.Label(side, textvariable=file_label, bg=PANEL, fg=MUTED, wraplength=220,
             font=('Segoe UI', 9)).pack(anchor='w', padx=15, pady=7)
    tk.Label(side, text='Chart title (optional)', bg=PANEL, fg=MUTED).pack(anchor='w', padx=15)
    ttk.Entry(side, textvariable=title_var, style='Dark.TEntry').pack(fill='x', padx=15, pady=(3, 7))
    section('02  SELECT SIGNALS')
    tk.Label(side, text='Defaults: Pfwd, RL, XL, DC Bias', bg=PANEL, fg=MUTED,
             font=('Segoe UI', 9)).pack(anchor='w', padx=15)
    for key in FIELDS:
        color = FIELDS[key][2]
        row = tk.Frame(side, bg=PANEL)
        row.pack(fill='x', padx=14, pady=1)
        tk.Label(row, text='●', bg=PANEL, fg=color).pack(side='left')
        ttk.Checkbutton(row, text=FIELDS[key][1], variable=selected_vars[key],
                        style='Dark.TCheckbutton', command=update_plot).pack(side='left', padx=3)
    section('03  SELECTION RULE')
    for text, var in [('Minimum Pfwd (W)', threshold_var), ('Minimum gap (s)', gap_var)]:
        tk.Label(side, text=text, bg=PANEL, fg=MUTED).pack(anchor='w', padx=15)
        ttk.Entry(side, textvariable=var, style='Dark.TEntry', width=14).pack(anchor='w', padx=15, pady=(3, 7))
    section('04  DISPLAY TIME RANGES')
    tk.Label(side, text='Minutes from first Tlog entry.\nLeave blank to show the full chart.',
             bg=PANEL, fg=MUTED, justify='left').pack(anchor='w', padx=15)
    for index, (start_var, end_var) in enumerate(range_vars, 1):
        tk.Label(side, text=f'Range {index}: start / end', bg=PANEL, fg=MUTED).pack(anchor='w', padx=15, pady=(6, 0))
        range_row = tk.Frame(side, bg=PANEL)
        range_row.pack(anchor='w', padx=15)
        ttk.Entry(range_row, textvariable=start_var, style='Dark.TEntry', width=10).pack(side='left')
        ttk.Entry(range_row, textvariable=end_var, style='Dark.TEntry', width=10).pack(side='left', padx=(6, 0))
    section('05  Y-AXIS RANGE')
    tk.Label(side, text='Set limits per signal; leave both blank for auto.',
             bg=PANEL, fg=MUTED, wraplength=220, justify='left').pack(anchor='w', padx=15)
    signal_names = {label: key for key, (_, label, _) in FIELDS.items()}
    y_signal = tk.StringVar(value=FIELDS[DEFAULT[0]][1])
    signal_select = ttk.Combobox(side, textvariable=y_signal, values=list(signal_names),
                                 state='readonly', width=24)
    signal_select.pack(anchor='w', padx=15, pady=(6, 3))
    tk.Label(side, text='Minimum / maximum', bg=PANEL, fg=MUTED).pack(anchor='w', padx=15)
    y_range_row = tk.Frame(side, bg=PANEL)
    y_range_row.pack(anchor='w', padx=15)
    y_min_entry = ttk.Entry(y_range_row, style='Dark.TEntry', width=10)
    y_min_entry.pack(side='left')
    y_max_entry = ttk.Entry(y_range_row, style='Dark.TEntry', width=10)
    y_max_entry.pack(side='left', padx=(6, 0))

    def select_y_signal(*_):
        minimum, maximum = y_range_vars[signal_names[y_signal.get()]]
        y_min_entry.configure(textvariable=minimum)
        y_max_entry.configure(textvariable=maximum)

    signal_select.bind('<<ComboboxSelected>>', select_y_signal)
    select_y_signal()
    ttk.Button(side, text='↻  Recalculate & Plot', style='Accent.TButton', command=update_plot).pack(fill='x', padx=15, pady=(9, 9))
    section('06  EXPORT')
    ttk.Button(side, text='Save chart (PNG)', style='Tool.TButton', command=export_image).pack(fill='x', padx=15, pady=3)
    ttk.Button(side, text='Save selected data (CSV)', style='Tool.TButton', command=export_data).pack(fill='x', padx=15, pady=3)
    tk.Label(root, textvariable=status, bg=BG, fg='#67e8f9', anchor='w',
             font=('Segoe UI', 10)).pack(fill='x', padx=20, pady=(0, 10))
    placeholder = tk.Label(plot_area, text='Choose a Tlog file to display the selected RF samples', bg=PANEL,
             fg=MUTED, font=('Segoe UI', 13))
    placeholder.pack(pady=30)
    root.mainloop()


def main():
    parser = argparse.ArgumentParser(description='Quantum EVC Tlog plotting GUI')
    parser.add_argument('--self-test', metavar='TLOG', help='Headless parser and selection validation')
    args = parser.parse_args()
    if args.self_test:
        import matplotlib
        matplotlib.use('Agg')
        rows = read_tlog(args.self_test)
        points = select_last_points(rows)
        print(f'HF rows: {len(rows)}; selected: {len(points)}')
        print('First four:', [r['timestamp'] for r in points[:4]])
        if Path(args.self_test).name == '261220 rc175C.txt':
            assert len(points) == 476
            assert [r['timestamp'] for r in points[:4]] == [
                '152003,007.66', '152005,115.00', '152007,019.66', '152009,024.33']
        fig = build_figure(rows, points, DEFAULT, 'Quantum EVC | sample validation')
        out = Path(args.self_test).with_name('Quantum_EVC_GUI_validation.png')
        fig.savefig(out, dpi=140, facecolor=fig.get_facecolor())
        print('Validation plot:', out)
    else:
        launch_gui()

if __name__ == '__main__':
    main()
