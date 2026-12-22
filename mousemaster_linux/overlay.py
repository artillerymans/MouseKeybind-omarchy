"""Cairo overlay: original-position labels and staged keyboard help."""
import math

import cairo
import gi

gi.require_version('Pango', '1.0')
gi.require_version('PangoCairo', '1.0')
from gi.repository import Pango, PangoCairo

from .model import Rect


def rgb(value):
    return tuple(int(value[i:i + 2], 16) / 255 for i in (0, 2, 4))


INK = rgb('172033')
TEXT = rgb('F8FAFC')
MUTED = rgb('A9B8CC')
BLUE = rgb('38BDF8')
AMBER = rgb('FBBF24')


def rounded(cr, x, y, width, height, radius=8):
    radius = min(radius, width / 2, height / 2)
    cr.new_sub_path()
    for cx, cy, start in ((x + width - radius, y + radius, -math.pi / 2),
                          (x + width - radius, y + height - radius, 0),
                          (x + radius, y + height - radius, math.pi / 2),
                          (x + radius, y + radius, math.pi)):
        cr.arc(cx, cy, radius, start, start + math.pi / 2)
    cr.close_path()


def layout(cr, value, size, mono=False, bold=False, max_width=None):
    result = PangoCairo.create_layout(cr)
    font = Pango.FontDescription('monospace' if mono else 'Sans')
    font.set_weight(Pango.Weight.BOLD if bold else Pango.Weight.MEDIUM)
    font.set_absolute_size(size * Pango.SCALE)
    result.set_font_description(font)
    result.set_text(value, -1)
    if max_width is not None:
        result.set_width(max(1, round(max_width * Pango.SCALE)))
        result.set_ellipsize(Pango.EllipsizeMode.END)
    return result


def text(cr, value, x, y, size=14, color=TEXT, mono=False, bold=False, max_width=None):
    label = layout(cr, value, size, mono, bold, max_width)
    cr.move_to(x, y)
    cr.set_source_rgb(*color)
    PangoCairo.show_layout(cr, label)
    return label.get_pixel_size()


def card(cr, rect):
    # A small, solid frame gives stable text contrast on arbitrary app content.
    rounded(cr, rect.x + 2, rect.y + 5, rect.width, rect.height, 12)
    cr.set_source_rgba(0, 0, 0, .2)
    cr.fill()
    rounded(cr, rect.x, rect.y, rect.width, rect.height, 12)
    cr.set_source_rgb(*INK)
    cr.fill_preserve()
    cr.set_source_rgba(*MUTED, .35)
    cr.set_line_width(1)
    cr.stroke()


def label_chip(cr, value, x, y, size, prefix='', max_width=None):
    label = layout(cr, value.upper(), size, mono=True, bold=True)
    tw, th = label.get_pixel_size()
    if max_width is not None and tw + 10 > max_width:
        size *= max(1, max_width - 10) / max(1, tw)
        label = layout(cr, value.upper(), size, mono=True, bold=True)
        tw, th = label.get_pixel_size()
    rounded(cr, x, y, tw + 10, th + 4, 4)
    cr.set_source_rgba(*INK, .96)
    cr.fill_preserve()
    cr.set_source_rgba(*BLUE, .65 if prefix else .3)
    cr.set_line_width(1)
    cr.stroke()
    if prefix:
        attrs = Pango.AttrList()
        attr = Pango.attr_foreground_new(*(round(c * 65535) for c in MUTED))
        attr.start_index, attr.end_index = 0, len(prefix)
        attrs.insert(attr)
        label.set_attributes(attrs)
    cr.set_source_rgb(*TEXT)
    cr.move_to(x + 5, y + 2)
    PangoCairo.show_layout(cr, label)


def outline(cr, rect, color=BLUE, width=2):
    cr.rectangle(rect.x, rect.y, rect.width, rect.height)
    cr.set_source_rgba(*INK, .9)
    cr.set_line_width(width + 2)
    cr.stroke_preserve()
    cr.set_source_rgb(*color)
    cr.set_line_width(width)
    cr.stroke()


def grid(cr, rect, columns, rows, alpha=.24):
    for col in range(1, columns):
        x = rect.x + rect.width * col / columns
        cr.move_to(x, rect.y)
        cr.line_to(x, rect.y + rect.height)
    for row in range(1, rows):
        y = rect.y + rect.height * row / rows
        cr.move_to(rect.x, y)
        cr.line_to(rect.x + rect.width, y)
    cr.set_source_rgba(*INK, alpha)
    cr.set_line_width(2)
    cr.stroke_preserve()
    cr.set_source_rgba(*TEXT, alpha)
    cr.set_line_width(.7)
    cr.stroke()


def fine_label_layout(cr, value, width, height, preferred_size):
    """Fit actual font metrics, rather than forcing tiny 7pt labels."""
    size = min(14, preferred_size)
    label = layout(cr, value.upper(), size, mono=True, bold=True)
    ink, _ = label.get_pixel_extents()
    # Fit visible glyphs, not font line spacing; otherwise small cells waste
    # most of their height on ascender/descender padding instead of letters.
    scale = min(1, max(1, width - 4) / max(1, ink.width), max(1, height - 4) / max(1, ink.height))
    if scale < 1:
        label = layout(cr, value.upper(), size * scale, mono=True, bold=True)
    return label


def draw_fine_labels(cr, bounds, session, settings):
    for hint in session.matches:
        r = hint.rect
        label = fine_label_layout(cr, hint.label, r.width, r.height, settings.font_size * 4 / 3)
        ink, _ = label.get_pixel_extents()
        x, y = hint.center[0] - bounds.x, hint.center[1] - bounds.y
        cr.new_path()
        cr.move_to(round(x - ink.width / 2 - ink.x), round(y - ink.height / 2 - ink.y))
        PangoCairo.layout_path(cr, label)
        cr.set_source_rgba(*INK, .95)
        cr.set_line_width(1.6)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.stroke_preserve()
        cr.set_source_rgb(*TEXT)
        cr.fill()


def draw_hud(cr, width, height, selection, target, bounds, args):
    normal, fine = target is not None, selection.fine
    # Coarse labels occupy the whole screen: no safe area for a help card.
    if not normal and not fine:
        return
    stage = (4 if selection.precision else 3) if normal else (3 if selection.precision else 2)
    title = '已定位' if normal else '精确定位'
    caption = '点击后保持控制；退出后可打字' if normal else '输入标签直接定位；Shift + 末字母可细分'
    actions = ([('↑↓←→', '微调 / 长按加速'), (';', '单击'), (';;', '双击'), ("'", '右键'), ('右Shift', '中键'), ('.', '点击并退出'), ('F', '重选'), ('Esc', '退出')]
               if normal else [('Enter', '区域中心'), ('退格', '返回'), ('Tab', '换屏'), ('Esc', '退出')])
    if selection.precision and not normal:
        rect = selection.session.rect
        px, py = bounds.pixel_point(rect.center)
        title = '末级细分 · 原位九宫格'
        caption = f'{rect.width:.2f} × {rect.height:.2f} 逻辑像素 · 落点 {px}, {py}'
        if max(rect.width, rect.height) <= 1:
            caption = f'已到像素级 · 落点 {px}, {py} · 按 Enter 确认'
        actions = [('1–9', '123 上 / 456 中 / 789 下'), ('Enter', '确认落点'),
                   ('退格', '上一级'), ('Tab', '换屏'), ('Esc', '退出')]
    dock_width = min(820 if normal else 540, width - 32)
    # Wrap actual measured keycaps, rather than shrinking all the help text.
    positions, ax, row = [], 18, 0
    for key, description in actions:
        kw = layout(cr, key, 13, bold=True).get_pixel_size()[0] + 14
        dw = layout(cr, description, 13).get_pixel_size()[0]
        item_width = kw + 7 + dw + 20
        if ax + item_width > dock_width - 18 and ax > 18:
            ax, row = 18, row + 1
        positions.append((ax, row, kw, key, description))
        ax += item_width
    dock_height = 82 + row * 30 + (26 if normal else 0)
    target_y = target[1] - bounds.y if normal else selection.session.rect.center[1] - bounds.y
    y = height - dock_height - 16 if target_y < height / 2 else 16
    x = (width - dock_width) / 2
    if not normal:
        selected = selection.session.rect
        left, top = selected.x - bounds.x, selected.y - bounds.y
        right, bottom = left + selected.width, top + selected.height
        # Keep the entire fine region clear, including its border and the
        # card's shadow. Try edges first; omit help if there is no safe slot.
        candidates = ((cx, cy)
                      for cy in (y, height - dock_height - 16 if y == 16 else 16,
                                 (height - dock_height) / 2)
                      for cx in (x, 16, width - dock_width - 16))
        position = next(((cx, cy) for cx, cy in candidates
                         if 16 <= cx <= width - dock_width - 16
                         and 16 <= cy <= height - dock_height - 16
                         and (cx + dock_width + 8 <= left or cx >= right + 8
                              or cy + dock_height + 8 <= top or cy >= bottom + 8)), None)
        if position is None:
            return
        x, y = position
    card(cr, Rect(x, y, dock_width, dock_height))
    rounded(cr, x + 16, y + 13, 29, 29, 8)
    cr.set_source_rgb(*(AMBER if normal else BLUE))
    cr.fill()
    text(cr, str(stage), x + 25, y + 17, 16, INK, bold=True)
    text(cr, title, x + 56, y + 9, 18, bold=True)
    text(cr, caption, x + 56, y + 32, 12, MUTED, max_width=dock_width - 160)
    if not normal:
        value = selection.session.prefix.upper() or '…'
        if not selection.precision:
            text(cr, value, x + dock_width - 76, y + 15, 20, BLUE, mono=True, bold=True, max_width=60)
    for dx, line, kw, key, description in positions:
        ky = y + 54 + line * 30
        rounded(cr, x + dx, ky, kw, 22, 4)
        cr.set_source_rgba(*(AMBER if key == '.' else BLUE), .14)
        cr.fill()
        text(cr, key, x + dx + 7, ky + 2, 13, AMBER if key == '.' else TEXT, bold=True)
        text(cr, description, x + dx + kw + 7, ky + 2, 13, MUTED)
    if normal:
        button = {'left': '左键', 'right': '右键', 'middle': '中键'}[args.button]
        count = '双击' if args.double else '单击'
        text(cr, f'Enter  {button}{count}     F2  切换单 / 双击     Q / P  也可退出',
             x + 18, y + dock_height - 24, 12, MUTED, max_width=dock_width - 36)


def draw_overlay(cr, width, height, bounds, selection, target, settings, args):
    cr.set_operator(cairo.OPERATOR_SOURCE)
    cr.set_source_rgba(0, 0, 0, 0)
    cr.paint()
    cr.set_operator(cairo.OPERATOR_OVER)
    if target is not None:
        x, y = target[0] - bounds.x, target[1] - bounds.y
        cr.new_sub_path()
        cr.arc(x, y, 8, 0, math.tau)
        cr.set_source_rgb(*INK)
        cr.set_line_width(4)
        cr.stroke_preserve()
        cr.set_source_rgb(*AMBER)
        cr.set_line_width(2)
        cr.stroke()
    else:
        cr.set_source_rgba(*INK, .14)
        cr.paint()
        session = selection.session
        if selection.fine:
            source = Rect(session.rect.x - bounds.x, session.rect.y - bounds.y,
                          session.rect.width, session.rect.height)
            cr.rectangle(source.x, source.y, source.width, source.height)
            cr.set_operator(cairo.OPERATOR_CLEAR)
            cr.fill()
            cr.set_operator(cairo.OPERATOR_OVER)
            if selection.precision:
                if max(source.width, source.height) > 1:
                    grid(cr, source, 3, 3, .65)
                    outline(cr, source, width=.7)
                # Tiny cells cannot hold readable digits. Keep the spatial key
                # map in the help, not a magnified or detached selection panel.
                if min(source.width, source.height) / 3 >= 14:
                    draw_fine_labels(cr, bounds, session, settings)
                px, py = bounds.pixel_point(session.rect.center)
                x, y = px - bounds.x, py - bounds.y
                cr.new_path()
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    gap = max(7, math.ceil((source.width if dx else source.height) / 2) + 3)
                    cr.move_to(x + .5 + dx * gap, y + .5 + dy * gap)
                    cr.line_to(x + .5 + dx * (gap + 7), y + .5 + dy * (gap + 7))
                cr.set_source_rgba(*INK, .95)
                cr.set_line_width(3)
                cr.stroke_preserve()
                cr.set_source_rgb(*AMBER)
                cr.set_line_width(1)
                cr.stroke()
                cr.rectangle(x, y, 1, 1)
                cr.fill()
            else:
                grid(cr, source, session.columns, session.rows, .12)
                outline(cr, source)
                draw_fine_labels(cr, bounds, session, settings)
        else:
            grid(cr, Rect(0, 0, width, height), session.columns, session.rows, .10)
            for hint in session.matches:
                x, y = hint.center[0] - bounds.x, hint.center[1] - bounds.y
                size = min(settings.font_size * 4 / 3, hint.rect.height * .38)
                tw, th = layout(cr, hint.label.upper(), size, mono=True, bold=True).get_pixel_size()
                label_chip(cr, hint.label, x - (tw + 10) / 2, y - (th + 4) / 2,
                           size, session.prefix, hint.rect.width - 8)
    draw_hud(cr, width, height, selection, target, bounds, args)
