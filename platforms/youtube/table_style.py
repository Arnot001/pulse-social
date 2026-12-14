"""Dark table elements confined to YouTube; leave the app's ttk theme alone."""
from tkinter import ttk


def install_youtube_table_style(master):
    style = ttk.Style(master)
    # Vista's native field and heading border have no colour options.
    # Clone only the pieces that paint surfaces from Tk's clam theme.
    mapping = {
        'PulseYT.Treeview.field': 'Treeview.field',
        'PulseYT.Treeheading.cell': 'Treeheading.cell',
        'PulseYT.Treeheading.border': 'Treeheading.border',
    }
    existing = set(style.element_names())
    for name, original in mapping.items():
        if name not in existing:
            style.element_create(name, 'from', 'clam', original)
    style.layout('PulseYT.Treeview', [
        ('PulseYT.Treeview.field', {'sticky': 'nswe', 'border': 1, 'children': [
            ('Treeview.padding', {'sticky': 'nswe', 'children': [
                ('Treeview.treearea', {'sticky': 'nswe'}),
            ]}),
        ]}),
    ])
    style.layout('PulseYT.Treeview.Heading', [
        ('PulseYT.Treeheading.cell', {'sticky': 'nswe'}),
        ('PulseYT.Treeheading.border', {'sticky': 'nswe', 'children': [
            ('Treeheading.padding', {'sticky': 'nswe', 'children': [
                ('Treeheading.image', {'side': 'right', 'sticky': ''}),
                ('Treeheading.text', {'sticky': 'we'}),
            ]}),
        ]}),
    ])
    style.configure('PulseYT.Treeview', background='#101827', fieldbackground='#101827',
                    foreground='#f8f9fc', bordercolor='#242f44', lightcolor='#101827', rowheight=24)
    style.configure('PulseYT.Treeview.Heading', background='#202c42', foreground='#f8f9fc',
                    lightcolor='#202c42', darkcolor='#202c42', bordercolor='#242f44',
                    relief='flat', borderwidth=1, padding=(6, 4))
    style.map('PulseYT.Treeview', background=[('selected', '#5b164a')],
              foreground=[('selected', '#ffffff')])
    style.map('PulseYT.Treeview.Heading', background=[('pressed', '#5b164a'), ('active', '#2c3b54')])
    return style

