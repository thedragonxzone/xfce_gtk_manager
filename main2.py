#!/usr/bin/env python3
import os
import re
import gi
import subprocess

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, Pango

CONFIG_DIR = os.path.expanduser("~/.config")
GTK3_CSS = os.path.join(CONFIG_DIR, "gtk-3.0", "gtk.css")
GTK4_CSS = os.path.join(CONFIG_DIR, "gtk-4.0", "gtk.css")

USER_BLOCK_START = "/* >>> XFCE_COLOR_TUNER_USER */"
USER_BLOCK_END = "/* <<< XFCE_COLOR_TUNER_USER */"
CUSTOM_CSS_START = "/* >>> MANUAL_CUSTOM_CSS */"
CUSTOM_CSS_END = "/* <<< MANUAL_CUSTOM_CSS */"

def ensure_dir(path: str):
    d = os.path.dirname(path)
    if not os.path.isdir(d):
        os.makedirs(d, exist_ok=True)

def rgba_to_hex(rgba: Gdk.RGBA) -> str:
    r = int(rgba.red * 255 + 0.5)
    g = int(rgba.green * 255 + 0.5)
    b = int(rgba.blue * 255 + 0.5)
    return f"#{r:02x}{g:02x}{b:02x}"

def read_existing_config():
    config = {
        "colors": {},
        "opts": {
            "use_borders": True,
            "use_shadows": True,
            "tab_top": True,
            "force_sidebar": True,
            "flat_menu": True,
            "btn_brightness": 1.25,
            "btn_radius": 12,
            "menu_radius": 6,
            "sel_contrast": 0.85,
            "tab_width": 2,
        },
        "custom_css": ""
    }
    
    if not os.path.isfile(GTK3_CSS):
        return config

    try:
        with open(GTK3_CSS, "r", encoding="utf-8") as f:
            content = f.read()
    except Exception:
        return config

    names = [
        "user_bg", "user_fg", "user_accent", "user_selection",
        "user_panel_bg", "user_panel_fg", "user_panel_hover",
        "user_clock_bg", "user_clock_fg",
        "user_pager_active_bg", "user_pager_active_fg",
        "user_view_bg", "user_sidebar_bg", "user_sidebar_fg", "user_entry_bg",
    ]
    for name in names:
        pattern = rf"@define-color\s+{name}\s+([#0-9A-Fa-f]+)\s*;"
        m = re.search(pattern, content)
        if m:
            config["colors"][name] = m.group(1)

    bool_keys = ["use_borders", "use_shadows", "tab_top", "force_sidebar", "flat_menu"]
    for key in bool_keys:
        regex = f"OPT: {key}=([01])"
        m = re.search(regex, content)
        if m:
            config["opts"][key] = (m.group(1) == "1")

    num_keys = ["btn_brightness", "btn_radius", "menu_radius", "sel_contrast", "tab_width"]
    for key in num_keys:
        regex = f"OPT: {key}=([\d\.]+)"
        m = re.search(regex, content)
        if m:
            try:
                val = float(m.group(1))
                if key in ["btn_radius", "menu_radius", "tab_width"]:
                    val = int(val)
                config["opts"][key] = val
            except ValueError:
                pass

    pattern_custom = re.compile(re.escape(CUSTOM_CSS_START) + r"(.*?)" + re.escape(CUSTOM_CSS_END), re.DOTALL)
    m_custom = pattern_custom.search(content)
    if m_custom:
        config["custom_css"] = m_custom.group(1).strip()

    return config


class ColorRoleRow(Gtk.Box):
    def __init__(self, label_text, default_hex):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.set_border_width(4)
        label = Gtk.Label(label=label_text)
        label.set_xalign(0.0)
        self.button = Gtk.ColorButton()
        rgba = Gdk.RGBA()
        rgba.parse(default_hex)
        self.button.set_rgba(rgba)
        self.pack_start(label, True, True, 0)
        self.pack_start(self.button, False, False, 0)

    def get_hex(self):
        rgba = self.button.get_rgba()
        return rgba_to_hex(rgba)


class MainWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="XFCE / GTK Color Tuner - Dragon Kolorator")
        
        katalog_skryptu = os.path.dirname(os.path.abspath(__file__))
        sciezka_do_ikony = os.path.join(katalog_skryptu, "XGM_ikona.svg")
        print(f"Szukam ikony tutaj: {sciezka_do_ikony}")
        try:
            self.set_icon_from_file(sciezka_do_ikony)
        except Exception as e:
            print(f"BŁĄD: Nie udało się wczytać ikony! {e}")
        self.set_border_width(10)
        self.set_default_size(600, 800)

        data = read_existing_config()
        colors = data["colors"]
        self.opts = data["opts"]
        self.loaded_custom_css = data.get("custom_css", "")

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.add(vbox)

        notebook = Gtk.Notebook()
        vbox.pack_start(notebook, True, True, 0)

        # --- TAB 1 ---
        gtk_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        gtk_box.set_border_width(6)
        self.role_bg = ColorRoleRow("Tło okien (bg)", colors.get("user_bg", "#20242b"))
        self.role_fg = ColorRoleRow("Tekst (fg)", colors.get("user_fg", "#e5e9f0"))
        self.role_accent = ColorRoleRow("Akcent (accent)", colors.get("user_accent", "#83f27a"))
        self.role_selection = ColorRoleRow("Zaznaczenie (selection)", colors.get("user_selection", "#3b4252"))
        for r in (self.role_bg, self.role_fg, self.role_accent, self.role_selection):
            gtk_box.pack_start(r, False, False, 0)
        notebook.append_page(gtk_box, Gtk.Label(label="GTK Kolory"))

        # --- TAB 2 ---
        panel_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        panel_box.set_border_width(6)
        self.role_panel_bg = ColorRoleRow("Panel tło", colors.get("user_panel_bg", "#2b303b"))
        self.role_panel_fg = ColorRoleRow("Panel tekst/ikony", colors.get("user_panel_fg", "#e5e9f0"))
        
        # Hover - Zostawiamy opcję w configu, ale w CSS użyjemy transparent/rgba
        # self.role_panel_hover = ColorRoleRow("Panel Hover (najazd)", colors.get("user_panel_hover", "#4b505b"))
        # panel_box.pack_start(self.role_panel_hover, False, False, 0)
        
        panel_box.pack_start(Gtk.HSeparator(), False, False, 5)
        self.role_clock_bg = ColorRoleRow("Tło zegarka", colors.get("user_clock_bg", "#414b5e"))
        self.role_clock_fg = ColorRoleRow("Tekst zegarka", colors.get("user_clock_fg", "#00adfc"))

        panel_box.pack_start(Gtk.HSeparator(), False, False, 5)
        self.role_pager_active_bg = ColorRoleRow("Tło aktywnego Workspace", colors.get("user_pager_active_bg", "#333333"))
        self.role_pager_active_fg = ColorRoleRow("Tekst aktywnego Workspace", colors.get("user_pager_active_fg", "#00e31e"))

        for r in (self.role_panel_bg, self.role_panel_fg, self.role_clock_bg, self.role_clock_fg, self.role_pager_active_bg, self.role_pager_active_fg):
            panel_box.pack_start(r, False, False, 0)
        notebook.append_page(panel_box, Gtk.Label(label="XFCE Panel"))

        # --- TAB 3 ---
        dialog_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        dialog_box.set_border_width(6)
        self.role_view_bg = ColorRoleRow("Tło list / widoków", colors.get("user_view_bg", "#262a34"))
        self.role_sidebar_bg = ColorRoleRow("Tło panelu bocznego", colors.get("user_sidebar_bg", "#2b303b"))
        self.role_sidebar_fg = ColorRoleRow("Tekst panelu bocznego", colors.get("user_sidebar_fg", "#e5e9f0"))
        self.role_entry_bg = ColorRoleRow("Tło pól tekstowych", colors.get("user_entry_bg", "#303545"))
        for r in (self.role_view_bg, self.role_sidebar_bg, self.role_sidebar_fg, self.role_entry_bg):
            dialog_box.pack_start(r, False, False, 0)
        notebook.append_page(dialog_box, Gtk.Label(label="Widoki"))

        # --- TAB 4 ---
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        style_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        style_box.set_border_width(15)
        scrolled.add(style_box)

        style_box.pack_start(self.create_header("Menu Start i Panel"), False, False, 0)
        self.chk_flat_menu = Gtk.CheckButton(label="Płaskie Menu Start (Whisker)")
        self.chk_flat_menu.set_active(self.opts["flat_menu"])
        style_box.pack_start(self.chk_flat_menu, False, False, 0)
        self.scale_menu_radius = self.create_slider("Zaokrąglenie w menu", 0, 24, 1, self.opts["menu_radius"])
        style_box.pack_start(self.scale_menu_radius, False, False, 0)

        style_box.pack_start(Gtk.HSeparator(), False, False, 5)
        style_box.pack_start(self.create_header("Przyciski"), False, False, 0)
        self.scale_btn_radius = self.create_slider("Zaokrąglenie przycisków (i panelu)", 0, 24, 1, self.opts["btn_radius"])
        style_box.pack_start(self.scale_btn_radius, False, False, 0)
        self.scale_btn_bright = self.create_slider("Jasność przycisków", 1.0, 1.8, 0.05, self.opts["btn_brightness"])
        style_box.pack_start(self.scale_btn_bright, False, False, 0)

        style_box.pack_start(Gtk.HSeparator(), False, False, 5)
        style_box.pack_start(self.create_header("Zaznaczenie"), False, False, 0)
        self.chk_borders = Gtk.CheckButton(label="Włącz ramki przy zaznaczeniu")
        self.chk_borders.set_active(self.opts["use_borders"])
        style_box.pack_start(self.chk_borders, False, False, 0)
        self.scale_sel_contrast = self.create_slider("Kontrast ramki", 0.4, 1.6, 0.1, self.opts["sel_contrast"])
        style_box.pack_start(self.scale_sel_contrast, False, False, 0)
        self.chk_shadows = Gtk.CheckButton(label="Włącz cienie")
        self.chk_shadows.set_active(self.opts["use_shadows"])
        style_box.pack_start(self.chk_shadows, False, False, 0)

        style_box.pack_start(Gtk.HSeparator(), False, False, 5)
        style_box.pack_start(self.create_header("Zakładki"), False, False, 0)
        self.chk_tab_top = Gtk.CheckButton(label="Aktywna linia NA GÓRZE")
        self.chk_tab_top.set_active(self.opts["tab_top"])
        style_box.pack_start(self.chk_tab_top, False, False, 0)
        self.scale_tab_width = self.create_slider("Grubość linii", 1, 8, 1, self.opts["tab_width"])
        style_box.pack_start(self.scale_tab_width, False, False, 0)

        style_box.pack_start(Gtk.HSeparator(), False, False, 5)
        style_box.pack_start(self.create_header("Fixes"), False, False, 0)
        self.chk_force_sidebar = Gtk.CheckButton(label="Wymuś kolor Panelu Bocznego (zachowaj zaokrąglenia)")
        self.chk_force_sidebar.set_active(self.opts["force_sidebar"])
        style_box.pack_start(self.chk_force_sidebar, False, False, 0)

        notebook.append_page(scrolled, Gtk.Label(label="Pełna Kontrola Stylu"))

        # --- TAB 5 ---
        custom_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        custom_vbox.set_border_width(10)
        lbl_info = Gtk.Label(label="Własny CSS (najwyższy priorytet)")
        lbl_info.set_xalign(0)
        custom_vbox.pack_start(lbl_info, False, False, 0)
        
        scrolled_custom = Gtk.ScrolledWindow()
        scrolled_custom.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.text_view_custom = Gtk.TextView()
        self.text_view_custom.set_wrap_mode(Gtk.WrapMode.NONE)
        self.text_view_custom.get_buffer().set_text(self.loaded_custom_css)
        scrolled_custom.add(self.text_view_custom)
        custom_vbox.pack_start(scrolled_custom, True, True, 0)
        notebook.append_page(custom_vbox, Gtk.Label(label="Własny CSS"))

        # --- BUTTONS ---
        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        vbox.pack_start(btn_box, False, False, 0)

        self.preview_btn = Gtk.Button(label="Podgląd CSS")
        self.preview_btn.connect("clicked", self.on_preview_clicked)
        btn_box.pack_start(self.preview_btn, False, False, 0)

        self.apply_btn = Gtk.Button(label="Zastosuj + Restart Panelu")
        self.apply_btn.get_style_context().add_class("suggested-action")
        self.apply_btn.connect("clicked", self.on_apply_clicked)
        btn_box.pack_end(self.apply_btn, False, False, 0)

    def create_header(self, text):
        lbl = Gtk.Label(label=f"<b>{text}</b>")
        lbl.set_use_markup(True)
        lbl.set_xalign(0)
        return lbl

    def create_slider(self, label_text, min_val, max_val, step, default_val):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        lbl = Gtk.Label(label=label_text)
        lbl.set_xalign(0)
        lbl.set_margin_top(4)
        box.pack_start(lbl, False, False, 0)
        scale = Gtk.HScale.new_with_range(min_val, max_val, step)
        scale.set_value(default_val)
        if step < 1: scale.set_digits(2)
        else: scale.set_digits(0)
        scale.set_value_pos(Gtk.PositionType.RIGHT)
        box.pack_start(scale, False, False, 0)
        return box

    def build_auto_css(self) -> str:
        bg = self.role_bg.get_hex()
        fg = self.role_fg.get_hex()
        accent = self.role_accent.get_hex()
        selection = self.role_selection.get_hex()
        panel_bg = self.role_panel_bg.get_hex()
        panel_fg = self.role_panel_fg.get_hex()
        
        clock_bg = self.role_clock_bg.get_hex()
        clock_fg = self.role_clock_fg.get_hex()
        pager_act_bg = self.role_pager_active_bg.get_hex()
        pager_act_fg = self.role_pager_active_fg.get_hex()
        view_bg = self.role_view_bg.get_hex()
        sidebar_bg = self.role_sidebar_bg.get_hex()
        sidebar_fg = self.role_sidebar_fg.get_hex()
        entry_bg = self.role_entry_bg.get_hex()

        use_borders = self.chk_borders.get_active()
        use_shadows = self.chk_shadows.get_active()
        tab_top = self.chk_tab_top.get_active()
        force_sidebar = self.chk_force_sidebar.get_active()
        flat_menu = self.chk_flat_menu.get_active()
        
        def get_val(box):
            for c in box.get_children():
                if isinstance(c, Gtk.Scale): return c.get_value()
            return 0.0

        btn_brightness = get_val(self.scale_btn_bright)
        btn_radius = int(get_val(self.scale_btn_radius))
        menu_radius = int(get_val(self.scale_menu_radius))
        sel_contrast = get_val(self.scale_sel_contrast)
        tab_width = int(get_val(self.scale_tab_width))

        buf = self.text_view_custom.get_buffer()
        manual_css = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True)

        opts_comment = f"""
/* CONFIG_START
   OPT: use_borders={1 if use_borders else 0}
   OPT: use_shadows={1 if use_shadows else 0}
   OPT: tab_top={1 if tab_top else 0}
   OPT: force_sidebar={1 if force_sidebar else 0}
   OPT: flat_menu={1 if flat_menu else 0}
   OPT: btn_brightness={btn_brightness:.2f}
   OPT: btn_radius={btn_radius}
   OPT: menu_radius={menu_radius}
   OPT: sel_contrast={sel_contrast:.2f}
   OPT: tab_width={tab_width}
   CONFIG_END */
"""
        sel_extra = ""
        if use_borders: sel_extra += f"outline: 1px solid shade(@user_selection, {sel_contrast:.2f});\n"
        if use_shadows: sel_extra += "box-shadow: inset 0 0 0 1px shade(@user_selection, 1.15);\n"
        else: sel_extra += "box-shadow: none;\n"

        whisker_style = ""
        if flat_menu: whisker_style = "background-color: transparent; border: none; box-shadow: none;"
        else: whisker_style = f"background-color: shade(@user_bg, {btn_brightness:.2f}); border: 1px solid shade(@user_bg, 0.9);"

        # SIDEBAR RESCUE
        sidebar_css = ""
        if force_sidebar:
            sidebar_css = """
/* MAGNETIC-DARK SIDEBAR FIX */
.sidebar, stacksidebar.sidebar, .places-sidebar, GtkPlacesSidebar, placessidebar {
    background-color: transparent !important;
    background-image: none !important;
    border: none !important;
}
placessidebar.sidebar > viewport.frame {
    background-color: @user_sidebar_bg !important;
    border-radius: 14px !important;
    border: none !important;
}
.sidebar .view, .places-sidebar .view {
    background-color: @user_sidebar_bg !important;
    border-radius: 14px !important;
}
.sidebar label, .places-sidebar label, GtkPlacesSidebar label, placessidebar label {
    color: @user_sidebar_fg !important;
    text-shadow: none !important;
}
.sidebar row:hover, .places-sidebar row:hover, placessidebar.sidebar row:hover {
    background-color: shade(@user_sidebar_bg, 1.1) !important;
    color: @user_sidebar_fg !important;
}
.sidebar row:selected, .places-sidebar row:selected, placessidebar.sidebar row:selected {
    background-color: @user_selection !important;
    color: @user_fg !important;
}
"""
        else:
            sidebar_css = """
sidebar, .sidebar, .places-sidebar, GtkPlacesSidebar {
    background-color: @user_sidebar_bg;
    color: @user_sidebar_fg;
}
"""

        if tab_top:
            tab_style = f"border-top: {tab_width}px solid transparent; border-bottom: none;"
            tab_act = "border-top-color: @user_accent;"
        else:
            tab_style = f"border-bottom: {tab_width}px solid transparent; border-top: none;"
            tab_act = "border-bottom-color: @user_accent;"

        # PAGER LOOP
        pager_rules = []
        for i in range(1, 101):
            base_id = f"#pager-{i}"
            
            # 1. BASE: TRANSPARENT (Reset)
            pager_rules.append(f"{base_id} button, {base_id} #xfce-panel-toggle-button {{ background-color: transparent !important; background-image: none !important; border: none !important; box-shadow: none !important; }}")
            
            # 2. HOVER (Lekkie rozjaśnienie - 15% bieli)
            pager_rules.append(f"{base_id} button:hover, {base_id} #xfce-panel-toggle-button:hover {{ background-color: rgba(255, 255, 255, 0.15) !important; transition: background 0.2s; }}")
            
            # 3. ACTIVE (Kolor użytkownika + usuwanie obrazków/cieni)
            selectors_active = [
                f"{base_id} button:checked", 
                f"{base_id} button:active", 
                f"{base_id} button:selected",
                f"{base_id} #xfce-panel-toggle-button:checked", 
                f"{base_id} #xfce-panel-toggle-button:active",
                # Dodajemy też klasę .flat i .toggle, których używają niektóre motywy
                f"{base_id} button.flat:checked",
                f"{base_id} button.toggle:checked"
            ]
            pager_rules.append(", ".join(selectors_active) + " { background-color: @user_pager_active_bg !important; background-image: none !important; box-shadow: none !important; opacity: 1 !important; }")

            # 4. ACTIVE + HOVER (Utrzymanie koloru aktywnego przy najechaniu)
            selectors_active_hover = [
                f"{base_id} button:checked:hover", 
                f"{base_id} #xfce-panel-toggle-button:checked:hover",
                f"{base_id} button:active:hover", 
                f"{base_id} #xfce-panel-toggle-button:active:hover"
            ]
            # Lekko rozjaśniamy kolor aktywny, żeby było widać interakcję
            pager_rules.append(", ".join(selectors_active_hover) + " { background-color: shade(@user_pager_active_bg, 1.1) !important; background-image: none !important; }")

            # 5. TEXT COLOR (Wymuszenie koloru tekstu na label)
            selectors_fg = [
                f"{base_id} button:checked label", f"{base_id} #xfce-panel-toggle-button:checked label",
                f"{base_id} button:active label", f"{base_id} #xfce-panel-toggle-button:active label",
                f"{base_id} button:checked:hover label", f"{base_id} #xfce-panel-toggle-button:checked:hover label"
            ]
            pager_rules.append(", ".join(selectors_fg) + " { color: @user_pager_active_fg !important; text-shadow: none !important; }")

        pager_css_block = "\n".join(pager_rules)

        css = f"""/* >>> XFCE_COLOR_TUNER_START */
{opts_comment}

@define-color user_bg        {bg};
@define-color user_fg        {fg};
@define-color user_accent    {accent};
@define-color user_selection {selection};
@define-color user_panel_bg {panel_bg};
@define-color user_panel_fg {panel_fg};
@define-color user_clock_bg {clock_bg};
@define-color user_clock_fg {clock_fg};
@define-color user_pager_active_bg {pager_act_bg};
@define-color user_pager_active_fg {pager_act_fg};
@define-color user_view_bg    {view_bg};
@define-color user_sidebar_bg {sidebar_bg};
@define-color user_sidebar_fg {sidebar_fg};
@define-color user_entry_bg   {entry_bg};

window, dialog, .background {{ background-color: @user_bg; color: @user_fg; }}
*, text, .view {{ color: @user_fg; }}
.view, textview, iconview, .sidebar, list, row {{ background-image: none; }}

.selection, selection, text selection, .view:selected, treeview.view:selected, iconview:selected, 
row:selected, flowbox flowboxchild:selected {{ background-color: @user_selection; color: @user_fg; {sel_extra} }}
.view:selected:focus, treeview.view:selected:focus {{ outline: 1px solid @user_accent; }}

button, .button {{ border-radius: {btn_radius}px; background-image: none; box-shadow: none; background-color: shade(@user_bg, {btn_brightness:.2f}); border: 1px solid shade(@user_bg, 0.9); color: @user_fg; }}
button:hover, .button:hover {{ background-color: @user_selection; border-color: shade(@user_selection, 0.8); }}
button:checked, .button:checked {{ background-color: @user_accent; color: #111; border-color: shade(@user_accent, 0.8); }}

/* --- PANEL BUTTONS --- */
/* Wszystkie przyciski na panelu (oprócz pagera, który nadpiszemy) */
.xfce4-panel button {{
    border-radius: {btn_radius}px;
    margin: 1px 2px;
    border: none;
    box-shadow: none;
    background-image: none;
}}

/* Domyślnie przezroczyste, jeśli nie są wciśnięte */
.xfce4-panel button:not(:checked):not(:active):not(:selected) {{
    background-color: transparent;
}}

/* Hover -> Delikatne rozjaśnienie (15% bieli) zamiast koloru */
.xfce4-panel button:hover {{
    background-color: rgba(255, 255, 255, 0.15);
    transition: background 0.2s;
}}

/* --- PAGER OVERRIDE (MOCNE NADPISANIE DLA WORKSPACE) --- */
{pager_css_block}

/* ZEGAR */
#clock-button {{ background-color: @user_clock_bg; color: @user_clock_fg; margin: 2px; padding: 2px 6px; border-radius: 4px; }}
#clock-button * {{ color: @user_clock_fg; }}

windowbuttons button:checked, windowbuttons button:active, .tasklist button:checked, .tasklist button:active {{ background-color: shade(@user_panel_bg, 1.4); box-shadow: inset 0 -2px @user_accent; }}

a, .link, label.link {{ color: @user_accent; }}
.view, textview.view, treeview.view, iconview.view {{ background-color: @user_view_bg; color: @user_fg; }}

#whiskermenu-window button, #whiskermenu-window treeview, #whiskermenu-window iconview {{ border-radius: {menu_radius}px; {whisker_style} color: @user_fg; }}
#whiskermenu-window button:hover, #whiskermenu-window treeview:hover, #whiskermenu-window iconview:hover {{ background-color: @user_selection; border-color: shade(@user_selection, 0.8); color: @user_fg; }}

/* --- SIDEBAR SECTION --- */
{sidebar_css}

entry, spinbutton, combobox {{ background-color: @user_entry_bg; color: @user_fg; border: 1px solid shade(@user_entry_bg, 0.8); background-image: none; border-radius: {max(2, btn_radius - 2)}px; }}
entry:focus {{ border-color: @user_accent; }}

notebook {{ background-color: @user_bg; border: none; }}
notebook > header {{ background-color: shade(@user_bg, 0.85); border-bottom: 1px solid shade(@user_bg, 0.7); }}
notebook > header tab {{ background-color: transparent; color: shade(@user_fg, 0.6); padding: 6px 12px; margin: 0; {tab_style} }}
notebook > header tab:hover {{ background-color: shade(@user_bg, 0.95); }}
notebook > header tab:checked {{ background-color: @user_bg; color: @user_fg; {tab_act} }}

.xfce4-panel {{ background-color: @user_panel_bg; color: @user_panel_fg; }}

{CUSTOM_CSS_START}
{manual_css}
{CUSTOM_CSS_END}

/* <<< XFCE_COLOR_TUNER_START_END */
"""
        return css

    @staticmethod
    def merge_with_user_block(path: str, auto_css: str) -> str:
        existing = ""
        if os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    existing = f.read()
            except Exception:
                existing = ""

        user_pattern = re.compile(re.escape(USER_BLOCK_START) + r"(.*?)" + re.escape(USER_BLOCK_END), re.DOTALL)
        m = user_pattern.search(existing)
        if m:
            user_css = m.group(1).strip("\n")
        else:
            user_css = "\n/* Miejsce na Twoje reguły. */\n"

        full = auto_css + "\n\n" + USER_BLOCK_START + "\n" + user_css + "\n" + USER_BLOCK_END + "\n"
        return full

    def on_preview_clicked(self, widget):
        css = self.build_auto_css()
        full = self.merge_with_user_block(GTK3_CSS, css)
        dialog = Gtk.MessageDialog(transient_for=self, flags=0, message_type=Gtk.MessageType.INFO, buttons=Gtk.ButtonsType.CLOSE, text="Podgląd CSS")
        dialog.format_secondary_text(full[:4000])
        dialog.run()
        dialog.destroy()

    def on_apply_clicked(self, widget):
        auto_css = self.build_auto_css()
        ensure_dir(GTK3_CSS)
        ensure_dir(GTK4_CSS)
        try:
            with open(GTK3_CSS, "w", encoding="utf-8") as f:
                f.write(self.merge_with_user_block(GTK3_CSS, auto_css))
            with open(GTK4_CSS, "w", encoding="utf-8") as f:
                f.write(self.merge_with_user_block(GTK4_CSS, auto_css))
            try:
                subprocess.Popen(["xfce4-panel", "-r"])
                self.show_info("Zapisano! Panel XFCE jest restartowany...")
            except Exception as e:
                self.show_info(f"Zapisano, restart nieudany: {e}")
        except Exception as e:
            self.show_error(str(e))

    def show_error(self, msg):
        dialog = Gtk.MessageDialog(transient_for=self, flags=0, message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.CLOSE, text="Błąd")
        dialog.format_secondary_text(msg)
        dialog.run()
        dialog.destroy()

    def show_info(self, msg):
        dialog = Gtk.MessageDialog(transient_for=self, flags=0, message_type=Gtk.MessageType.INFO, buttons=Gtk.ButtonsType.CLOSE, text="Info")
        dialog.format_secondary_text(msg)
        dialog.run()
        dialog.destroy()

def main():
    win = MainWindow()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()

if __name__ == "__main__":
    main()