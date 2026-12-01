"""Small pedal controls. Drawing and input only; no audio or device access."""
import math
import tkinter as tk


class RotaryDial:
    """A keyboard-accessible rotary readout backed by one existing Tk variable.

    Drag vertically, use the wheel, or press arrow keys; double-click restores
    the supplied default. Programmatic variable changes only redraw the dial.
    """
    def __init__(self, parent, label, detail, variable, low, high, default, command, colors, formatter):
        self.variable, self.low, self.high = variable, low, high
        self.default, self.command, self.formatter = default, command, formatter
        self.label, self.detail, self.colors = label, detail, colors
        self._focused = False
        self._drag_y = self._drag_value = None
        self.canvas = tk.Canvas(parent, width=150, height=154, highlightthickness=0,
                                takefocus=1, cursor='hand2', name=label.lower())
        self.canvas.bind('<Button-1>', self._press)
        self.canvas.bind('<B1-Motion>', self._drag)
        self.canvas.bind('<Double-Button-1>', lambda event: self.set_user_value(self.default))
        self.canvas.bind('<MouseWheel>', self._wheel)
        self.canvas.bind('<Up>', lambda event: self._step(1))
        self.canvas.bind('<Right>', lambda event: self._step(1))
        self.canvas.bind('<Down>', lambda event: self._step(-1))
        self.canvas.bind('<Left>', lambda event: self._step(-1))
        self.canvas.bind('<Home>', lambda event: self.set_user_value(self.low))
        self.canvas.bind('<End>', lambda event: self.set_user_value(self.high))
        self.canvas.bind('<FocusIn>', lambda event: self._focus(True))
        self.canvas.bind('<FocusOut>', lambda event: self._focus(False))
        self.canvas.bind('<Configure>', lambda event: self.draw())
        self._trace = variable.trace_add('write', lambda *args: self.draw()) if hasattr(variable, 'trace_add') else None
        self.draw()

    def grid(self, **options):
        self.canvas.grid(**options)

    def set_theme(self, colors):
        self.colors = colors
        self.draw()

    def _focus(self, focused):
        self._focused = focused
        self.draw()

    def _press(self, event):
        self.canvas.focus_set()
        self._drag_y, self._drag_value = event.y, float(self.variable.get())

    def _drag(self, event):
        if self._drag_y is not None:
            self.set_user_value(self._drag_value + (self._drag_y - event.y) * (self.high - self.low) / 140)

    def _wheel(self, event):
        if event.delta:
            self._step(1 if event.delta > 0 else -1)
        return 'break'

    def _step(self, direction):
        self.set_user_value(float(self.variable.get()) + direction * (self.high - self.low) / 100)
        return 'break'

    def set_user_value(self, value):
        value = min(self.high, max(self.low, float(value)))
        if value != float(self.variable.get()):
            self.variable.set(value)
        self.command(value)
        self.draw()
        return 'break'

    def draw(self):
        try:
            c, colors = self.canvas, self.colors
            width = max(120, c.winfo_width())
            center, cy, radius = width / 2, 53, 36
            value = float(self.variable.get())
            fraction = min(1, max(0, (value - self.low) / (self.high - self.low)))
            c.configure(background=colors['panel'])
            c.delete('all')
            for index in range(11):
                angle = math.radians(135 + 270 * index / 10)
                c.create_line(center + 43 * math.cos(angle), cy + 43 * math.sin(angle),
                              center + 47 * math.cos(angle), cy + 47 * math.sin(angle),
                              fill=colors['accent'] if index / 10 <= fraction else colors['border'], width=2)
            c.create_oval(center-radius, cy-radius+3, center+radius, cy+radius+3,
                          fill=colors['inset'], outline=colors['inset'])
            c.create_oval(center-radius, cy-radius, center+radius, cy+radius,
                          fill=colors['hover'], outline=colors['border'], width=2)
            c.create_oval(center-radius+5, cy-radius+5, center+radius-5, cy+radius-5,
                          fill=colors['panel'], outline=colors['border'])
            # Machined brass rim and a recessed enamel face; lighting is fixed
            # top-left, so every dial belongs to the same physical instrument.
            for inset,color in ((0,'#071019'),(2,'#c4b58d'),(4,'#716c5c'),(6,'#d9c99b'),(8,colors['inset'])):
                r=radius+2-inset
                c.create_oval(center-r,cy-r,center+r,cy+r,fill=color,outline=color)
            c.create_arc(center-radius,cy-radius,center+radius,cy+radius,start=35,extent=135,style='arc',outline='#f5e6ba',width=2)
            c.create_arc(center-radius,cy-radius,center+radius,cy+radius,start=215,extent=135,style='arc',outline='#050b10',width=3)
            # A satin cap with a directional bevel, rather than a flat disk.
            for step in range(12):
                r=29-step*.42;offset=step*.25
                color='#%02x%02x%02x'%(22+step*3,31+step*3,36+step*3)
                c.create_oval(center-r-offset,cy-r-offset,center+r-offset,cy+r-offset,
                              fill=color,outline=color)
            for index in range(24):
                a=math.radians(index*15)
                c.create_line(center+32*math.cos(a),cy+32*math.sin(a),
                              center+34*math.cos(a),cy+34*math.sin(a),fill='#b9ad8e')
            angle = math.radians(135 + 270 * fraction)
            c.create_line(center+1+12*math.cos(angle),cy+2+12*math.sin(angle),
                          center+1+27*math.cos(angle),cy+2+27*math.sin(angle),
                          fill='#03080c',width=6,capstyle='round')
            c.create_line(center + 12 * math.cos(angle), cy + 12 * math.sin(angle),
                          center + 27 * math.cos(angle), cy + 27 * math.sin(angle),
                          fill=colors['accent'], width=4, capstyle='round')
            if self._focused:
                c.create_oval(center-51, cy-51, center+51, cy+51, outline=colors['text'], dash=(2, 3))
            c.create_text(center, 102, text=self.formatter(value), fill=colors['accent'], font=('Consolas', 11, 'bold'))
            c.create_text(center, 122, text=self.label.upper(), fill=colors['text'], font=('Segoe UI Semibold', 11))
            c.create_text(center, 141, text=self.detail, fill=colors['muted'], font=('Segoe UI', 8))
        except tk.TclError:
            pass  # A pending variable trace can run while the window is closing.


class PedalSwitch:
    """A metal bezel and LED around a real focusable, named Tk button."""
    def __init__(self, parent, text, command, colors, *, primary=False, width=170):
        self.colors, self.primary, self.active = colors, primary, False
        self.canvas = tk.Canvas(parent, width=width, height=92 if primary else 74, highlightthickness=0)
        self.button = tk.Button(self.canvas, text=text, command=command, takefocus=True,
                                relief='flat', borderwidth=0, cursor='hand2',
                                font=('Segoe UI Semibold', 15 if primary else 10), wraplength=width-28)
        self._window = self.canvas.create_window(width/2, 43 if primary else 34, window=self.button,
                                                 width=width-30, height=54 if primary else 43)
        self.canvas.bind('<Configure>', lambda event: self.draw())
        self.draw()

    def grid(self, **options):
        self.canvas.grid(**options)

    def configure(self, **options):
        if 'active' in options:
            self.active = bool(options.pop('active'))
        if options:
            self.button.configure(**options)
        self.draw()

    def set_theme(self, colors):
        self.colors = colors
        self.draw()

    def draw(self):
        try:
            c, colors = self.canvas, self.colors
            width = max(120, c.winfo_width())
            height = 92 if self.primary else 74
            c.configure(background=colors['panel'])
            c.delete('bezel')
            c.create_rectangle(6, 9, width-6, height-7, fill=colors['inset'], outline=colors['border'], width=2, tags='bezel')
            c.create_rectangle(10, 6, width-10, height-11, fill=colors['border'], outline=colors['muted'], tags='bezel')
            c.create_line(12, 7, width-12, 7, fill=colors['text'], tags='bezel')
            led = colors['accent'] if self.active or self.primary else colors['inset']
            c.create_oval(width/2-3, height-8, width/2+3, height-2, fill=led, outline=colors['border'], tags='bezel')
            c.tag_lower('bezel')
            c.coords(self._window, width/2, 39 if self.primary else 31)
            c.itemconfigure(self._window, width=width-30)
            background = colors['accent'] if self.primary else colors['hover']
            foreground = colors['inset'] if self.primary else colors['text']
            self.button.configure(bg=background, fg=foreground, activebackground=colors['text'],
                                  activeforeground=colors['inset'], disabledforeground=colors['muted'],
                                  highlightbackground=colors['border'], highlightcolor=colors['accent'], highlightthickness=1)
        except tk.TclError:
            pass
