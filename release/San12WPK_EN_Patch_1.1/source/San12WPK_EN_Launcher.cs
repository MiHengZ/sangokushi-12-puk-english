// San12WPK_EN_Launcher.cs
// Bilingual launcher for Sangokushi 12 with Power Up Kit (Steam).
// It contains none of Koei Tecmo's artwork: the background and button
// bitmaps are read at runtime from the installed San12WPK_Launcher.exe.
//
// Build (done by build_launcher.bat):
//   csc /target:winexe /out:San12WPK_EN_Launcher.exe San12WPK_EN_Launcher.cs
//
// Settings are stored in San12WPK_EN_Launcher.ini next to the EXE:
//   [Launcher]
//   Language=en            (en or ja)
//   GameJP=San12WPK.exe
//   GameEN=San12WPK_EN.exe
//   ReadmeEN=README_EN.txt (optional; Readme.txt is used if missing)
//   [Output]               (read by RTK12_EN.dll, English version only)
//   Direct3D=1             (1 = Direct3D 11, 2 = Direct3D 9, 0 = classic Windows drawing)
//   SoundRaw=1             (1 = direct, without Windows sound effects; 0 = normal)

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Drawing.Text;
using System.Globalization;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

namespace San12Launcher
{
    static class Native
    {
        public const uint LOAD_LIBRARY_AS_DATAFILE = 0x00000002;
        public const uint LOAD_LIBRARY_AS_IMAGE_RESOURCE = 0x00000020;

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        public static extern IntPtr LoadLibraryEx(string lpFileName, IntPtr hFile, uint dwFlags);

        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern bool FreeLibrary(IntPtr hModule);

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        public static extern IntPtr FindResource(IntPtr hModule, string lpName, IntPtr lpType);

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true, EntryPoint = "FindResourceW")]
        public static extern IntPtr FindResourceById(IntPtr hModule, IntPtr lpName, IntPtr lpType);

        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern IntPtr LoadResource(IntPtr hModule, IntPtr hResInfo);

        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern IntPtr LockResource(IntPtr hResData);

        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern uint SizeofResource(IntPtr hModule, IntPtr hResInfo);

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode)]
        public static extern uint GetPrivateProfileString(string section, string key, string def,
            StringBuilder retVal, uint size, string filePath);

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode)]
        public static extern bool WritePrivateProfileString(string section, string key, string val, string filePath);
    }

    // Reads RT_BITMAP resources out of another EXE without running it.
    sealed class ResourceSource : IDisposable
    {
        IntPtr module = IntPtr.Zero;

        public ResourceSource(string path)
        {
            if (File.Exists(path))
                module = Native.LoadLibraryEx(path, IntPtr.Zero,
                    Native.LOAD_LIBRARY_AS_DATAFILE | Native.LOAD_LIBRARY_AS_IMAGE_RESOURCE);
        }

        public bool Ok { get { return module != IntPtr.Zero; } }

        public Bitmap GetBitmap(string name)
        {
            if (!Ok) return null;
            return FromResource(Native.FindResource(module, name, (IntPtr)2));
        }

        public Bitmap GetBitmap(int id)
        {
            if (!Ok) return null;
            return FromResource(Native.FindResourceById(module, (IntPtr)id, (IntPtr)2));
        }

        Bitmap FromResource(IntPtr hRes)
        {
            if (hRes == IntPtr.Zero) return null;
            IntPtr hData = Native.LoadResource(module, hRes);
            if (hData == IntPtr.Zero) return null;
            IntPtr p = Native.LockResource(hData);
            int size = (int)Native.SizeofResource(module, hRes);
            if (p == IntPtr.Zero || size < 40) return null;
            byte[] dib = new byte[size];
            Marshal.Copy(p, dib, 0, size);

            // Rebuild a .bmp file: BITMAPFILEHEADER + the DIB from the resource.
            int headerSize = BitConverter.ToInt32(dib, 0);
            int bitCount = BitConverter.ToInt16(dib, 14);
            int compression = headerSize >= 20 ? BitConverter.ToInt32(dib, 16) : 0;
            int clrUsed = headerSize >= 36 ? BitConverter.ToInt32(dib, 32) : 0;
            int palette = clrUsed != 0 ? clrUsed : (bitCount <= 8 ? (1 << bitCount) : 0);
            int masks = (compression == 3 && headerSize == 40) ? 12 : 0;
            int offBits = 14 + headerSize + masks + palette * 4;

            byte[] file = new byte[14 + size];
            file[0] = (byte)'B'; file[1] = (byte)'M';
            BitConverter.GetBytes(file.Length).CopyTo(file, 2);
            BitConverter.GetBytes(offBits).CopyTo(file, 10);
            Buffer.BlockCopy(dib, 0, file, 14, size);
            try
            {
                using (MemoryStream ms = new MemoryStream(file))
                using (Bitmap tmp = new Bitmap(ms))
                {
                    Bitmap copy = new Bitmap(tmp.Width, tmp.Height, PixelFormat.Format32bppArgb);
                    using (Graphics g = Graphics.FromImage(copy)) g.DrawImage(tmp, 0, 0, tmp.Width, tmp.Height);
                    return copy;
                }
            }
            catch { return null; }
        }

        public void Dispose()
        {
            if (module != IntPtr.Zero) { Native.FreeLibrary(module); module = IntPtr.Zero; }
        }
    }

    enum Lang { Japanese, English }

    // A button that draws one of four state images: Up, Hover (Focus), Down, Disabled.
    sealed class ImageButton : Control
    {
        public Bitmap ImgUp, ImgHover, ImgDown, ImgDisabled;
        bool hover, pressed;

        public ImageButton()
        {
            SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer |
                     ControlStyles.UserPaint | ControlStyles.ResizeRedraw | ControlStyles.Selectable, true);
            // Clicks are raised by OnMouseUp/OnKeyDown below, not by the standard handling.
            SetStyle(ControlStyles.StandardClick | ControlStyles.StandardDoubleClick, false);
            Cursor = Cursors.Hand;
            TabStop = true;
        }

        public void SetImages(Bitmap up, Bitmap hov, Bitmap down, Bitmap dis)
        {
            ImgUp = up; ImgHover = hov; ImgDown = down; ImgDisabled = dis;
            if (up != null) Size = up.Size;
            Invalidate();
        }

        protected override void OnMouseEnter(EventArgs e) { hover = true; Invalidate(); base.OnMouseEnter(e); }
        protected override void OnMouseLeave(EventArgs e) { hover = false; pressed = false; Invalidate(); base.OnMouseLeave(e); }
        protected override void OnGotFocus(EventArgs e) { Invalidate(); base.OnGotFocus(e); }
        protected override void OnLostFocus(EventArgs e) { Invalidate(); base.OnLostFocus(e); }

        protected override void OnMouseDown(MouseEventArgs e)
        {
            if (e.Button == MouseButtons.Left) { pressed = true; Focus(); Invalidate(); }
            base.OnMouseDown(e);
        }

        protected override void OnMouseUp(MouseEventArgs e)
        {
            bool fire = pressed && ClientRectangle.Contains(e.Location);
            pressed = false; Invalidate();
            base.OnMouseUp(e);
            if (fire) OnClick(EventArgs.Empty);
        }

        protected override void OnClick(EventArgs e)
        {
            // Clicks are raised from OnMouseUp / keyboard only.
            if (Enabled) base.OnClick(e);
        }

        protected override bool IsInputKey(Keys keyData)
        {
            return keyData == Keys.Enter || keyData == Keys.Space || base.IsInputKey(keyData);
        }

        protected override void OnKeyDown(KeyEventArgs e)
        {
            if (e.KeyCode == Keys.Enter || e.KeyCode == Keys.Space) { e.Handled = true; OnClick(EventArgs.Empty); }
            base.OnKeyDown(e);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            Bitmap img = ImgUp;
            if (!Enabled) img = ImgDisabled ?? ImgUp;
            else if (pressed) img = ImgDown ?? ImgUp;
            else if (hover || Focused) img = ImgHover ?? ImgUp;
            if (img != null) e.Graphics.DrawImageUnscaled(img, 0, 0);
            else e.Graphics.Clear(Color.DimGray);
        }
    }

    sealed class LauncherForm : Form
    {
        const string LINK_REGISTER = "http://www.gamecity.ne.jp/member/steam/index.htm";
        const string LINK_SUPPORT = "http://www.gamecity.ne.jp/support/";
        const string LINK_GITHUB = "https://github.com/MiHengZ";
        const string LINK_SURVEY = "http://www.gamecity.ne.jp/member/steam/enquete.htm";
        const string LINK_MYGC = "https://my.gamecity.ne.jp/appmygc/MyGCLogin";

        // Japanese title: 三國志12 with パワーアップキット
        const string TITLE_JA = "三國志12 with パワーアップキット";
        const string TITLE_EN = "Romance of the Three Kingdoms XII with Power Up Kit";
        const string LANG_JA = "日本語"; // 日本語

        class ButtonDef
        {
            public string Res; public int Y; public string English; public EventHandler Action;
            public int YEn;                 // position in English; 0 = not shown
            public ImageButton Control;
            public Bitmap[] Ja; public Bitmap[] En;
        }

        readonly string baseDir;
        readonly string iniPath;
        readonly List<ButtonDef> buttons = new List<ButtonDef>();
        readonly ComboBox langBox;
        Lang lang;
        Process game;

        public LauncherForm()
        {
            baseDir = AppDomain.CurrentDomain.BaseDirectory;
            iniPath = Path.Combine(baseDir, "San12WPK_EN_Launcher.ini");

            FormBorderStyle = FormBorderStyle.FixedSingle;
            MaximizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            AutoScaleMode = AutoScaleMode.None;
            ClientSize = new Size(620, 400);
            BackColor = Color.FromArgb(23, 14, 11);
            KeyPreview = true;

            string koeiLauncher = Path.Combine(baseDir, "San12WPK_Launcher.exe");
            try { Icon = Icon.ExtractAssociatedIcon(koeiLauncher); } catch { }

            // The Japanese side has every button of the original launcher; everything sits 12 px lower to make room for the language list.
            buttons.Add(new ButtonDef { Res = "GAME", Y = 28, YEn = 28, English = "Start Game", Action = StartGame });
            buttons.Add(new ButtonDef { Res = "README", Y = 88, YEn = 88, English = "Read Me First", Action = OpenReadme });
            buttons.Add(new ButtonDef { Res = "LINK", Y = 122, English = "Online Registration", Action = delegate { OpenUrl(LINK_REGISTER); } });
            buttons.Add(new ButtonDef { Res = "MANUAL", Y = 156, YEn = 122, English = "Manual", Action = delegate { OpenFile("San12WPK.pdf"); } });
            buttons.Add(new ButtonDef { Res = "QUERY", Y = 190, YEn = 190, English = "GitHub", Action = delegate { OpenUrl(lang == Lang.English ? LINK_GITHUB : LINK_SUPPORT); } });
            buttons.Add(new ButtonDef { Res = "LINKEN", Y = 224, English = "Survey", Action = delegate { OpenUrl(LINK_SURVEY); } });
            buttons.Add(new ButtonDef { Res = "LINKMG", Y = 258, English = "My GAMECITY", Action = delegate { OpenUrl(LINK_MYGC); } });
            buttons.Add(new ButtonDef { Res = "LINKCO", Y = 292, YEn = 156, English = "Startup Settings", Action = OpenSettings });
            buttons.Add(new ButtonDef { Res = "EXIT", Y = 332, YEn = 230, English = "Exit", Action = delegate { Close(); } });

            using (ResourceSource src = new ResourceSource(koeiLauncher))
            {
                Bitmap bg = src.GetBitmap(1002);
                if (bg != null) { BackgroundImage = bg; BackgroundImageLayout = ImageLayout.None; }

                foreach (ButtonDef b in buttons)
                {
                    b.Ja = new Bitmap[4];
                    string[] suffix = { "U", "F", "D", "X" };
                    for (int i = 0; i < 4; i++) b.Ja[i] = src.GetBitmap(b.Res + suffix[i]);
                    if (b.Ja[0] == null)
                    {
                        // Koei launcher not found: draw plain fallback buttons.
                        int h = b.Res == "GAME" ? 46 : 26;
                        for (int i = 0; i < 4; i++) b.Ja[i] = PlainButton(222, h, i);
                    }
                    for (int i = 0; i < 4; i++) if (b.Ja[i] == null) b.Ja[i] = b.Ja[0];
                    b.En = new Bitmap[4];
                    for (int i = 0; i < 4; i++) b.En[i] = RelabelButton(b.Ja[i], b.English, i == 3);

                    ImageButton c = new ImageButton();
                    c.Location = new Point(376, b.Y);
                    c.Size = b.Ja[0].Size;
                    c.Click += b.Action;
                    b.Control = c;
                    Controls.Add(c);
                }
            }

            langBox = new ComboBox();
            langBox.DropDownStyle = ComboBoxStyle.DropDownList;
            langBox.Items.Add(LANG_JA);
            langBox.Items.Add("English");
            langBox.Location = new Point(376, 3);
            langBox.Width = 222;
            langBox.TabIndex = 0;
            Controls.Add(langBox);
            for (int i = 0; i < buttons.Count; i++) buttons[i].Control.TabIndex = i + 1;

            lang = LoadLanguage();
            langBox.SelectedIndex = lang == Lang.English ? 1 : 0;
            langBox.SelectedIndexChanged += delegate
            {
                lang = langBox.SelectedIndex == 1 ? Lang.English : Lang.Japanese;
                WriteIni("Language", lang == Lang.English ? "en" : "ja");
                ApplyLanguage();
            };
            ApplyLanguage();

            Shown += delegate { buttons[0].Control.Focus(); };
        }

        protected override void OnKeyDown(KeyEventArgs e)
        {
            if (e.KeyCode == Keys.Escape) { e.Handled = true; Close(); }
            base.OnKeyDown(e);
        }

        void ApplyLanguage()
        {
            Text = lang == Lang.English ? TITLE_EN : TITLE_JA;
            foreach (ButtonDef b in buttons)
            {
                Bitmap[] s = lang == Lang.English ? b.En : b.Ja;
                b.Control.SetImages(s[0], s[1], s[2], s[3]);
                int y = lang == Lang.English ? b.YEn : b.Y;
                b.Control.Visible = y > 0;
                if (y > 0) b.Control.Top = y;
            }
        }

        // ---------- images ----------

        // Erases the Japanese caption by blending each row between the left and
        // right edges of the button face, then draws the English caption.
        static Bitmap RelabelButton(Bitmap src, string text, bool disabled)
        {
            int w = src.Width, h = src.Height;
            Bitmap dst = new Bitmap(src);
            int left = h > 30 ? 9 : 6; // first column of the button face (inside the gold frame)
            int right = w - 1 - left;
            for (int y = 0; y < h; y++)
            {
                Color a = src.GetPixel(left, y), b = src.GetPixel(right, y);
                for (int x = left + 1; x < right; x++)
                {
                    float t = (float)(x - left) / (right - left);
                    dst.SetPixel(x, y, Color.FromArgb(
                        (int)Math.Round(a.R + (b.R - a.R) * t),
                        (int)Math.Round(a.G + (b.G - a.G) * t),
                        (int)Math.Round(a.B + (b.B - a.B) * t)));
                }
            }
            using (Graphics g = Graphics.FromImage(dst))
            {
                g.TextRenderingHint = TextRenderingHint.AntiAliasGridFit;
                g.SmoothingMode = SmoothingMode.AntiAlias;
                float size = h > 30 ? 24f : 15f;
                Font font = MakeFont(size);
                // Shrink if a caption would not fit.
                while (g.MeasureString(text, font).Width > w - 2 * left - 8 && size > 8f)
                {
                    font.Dispose(); size -= 1f; font = MakeFont(size);
                }
                using (font)
                using (StringFormat sf = new StringFormat())
                using (SolidBrush br = new SolidBrush(disabled ? Color.FromArgb(90, 88, 84) : Color.FromArgb(32, 20, 10)))
                {
                    sf.Alignment = StringAlignment.Center;
                    sf.LineAlignment = StringAlignment.Center;
                    RectangleF r = new RectangleF(0, h > 30 ? 0 : -1, w, h - (h > 30 ? 0 : 1));
                    g.DrawString(text, font, br, r, sf);
                }
            }
            return dst;
        }

        static Font MakeFont(float px)
        {
            string[] families = { "Times New Roman", "Georgia", "Segoe UI" };
            foreach (string f in families)
            {
                try
                {
                    Font font = new Font(f, px, FontStyle.Bold, GraphicsUnit.Pixel);
                    if (font.Name == f) return font;
                    font.Dispose();
                }
                catch { }
            }
            return new Font(FontFamily.GenericSerif, px, FontStyle.Bold, GraphicsUnit.Pixel);
        }

        static Bitmap PlainButton(int w, int h, int state)
        {
            Color top, bottom;
            switch (state)
            {
                case 1: top = Color.FromArgb(255, 220, 90); bottom = Color.FromArgb(240, 180, 20); break;
                case 2: top = Color.FromArgb(255, 180, 40); bottom = Color.FromArgb(250, 150, 0); break;
                case 3: top = Color.FromArgb(150, 148, 144); bottom = Color.FromArgb(120, 118, 114); break;
                default: top = Color.FromArgb(240, 238, 222); bottom = Color.FromArgb(224, 220, 175); break;
            }
            Bitmap bmp = new Bitmap(w, h);
            using (Graphics g = Graphics.FromImage(bmp))
            using (LinearGradientBrush br = new LinearGradientBrush(new Rectangle(0, 0, w, h), top, bottom, 90f))
            using (Pen pen = new Pen(Color.FromArgb(190, 130, 20), 2f))
            {
                g.FillRectangle(br, 0, 0, w, h);
                g.DrawRectangle(pen, 1, 1, w - 2, h - 2);
            }
            return bmp;
        }

        // ---------- settings ----------

        string ReadIni(string key, string def)
        {
            StringBuilder sb = new StringBuilder(512);
            Native.GetPrivateProfileString("Launcher", key, def, sb, (uint)sb.Capacity, iniPath);
            return sb.ToString().Trim();
        }

        void WriteIni(string key, string value)
        {
            try { Native.WritePrivateProfileString("Launcher", key, value, iniPath); } catch { }
        }

        Lang LoadLanguage()
        {
            string v = ReadIni("Language", "").ToLowerInvariant();
            if (v == "ja" || v == "jp" || v == "japanese") return Lang.Japanese;
            if (v == "en" || v == "english") return Lang.English;
            return CultureInfo.CurrentUICulture.TwoLetterISOLanguageName == "ja" ? Lang.Japanese : Lang.English;
        }

        // ---------- actions ----------

        void StartGame(object sender, EventArgs e)
        {
            string exe = lang == Lang.English ? ReadIni("GameEN", "San12WPK_EN.exe") : ReadIni("GameJP", "San12WPK.exe");
            string path = Path.IsPathRooted(exe) ? exe : Path.Combine(baseDir, exe);
            if (!File.Exists(path))
            {
                Message(lang == Lang.English
                    ? "The game program was not found:\n" + path
                    : "ゲーム本体が見つかりません。\n" + path);
                return;
            }
            try
            {
                ProcessStartInfo psi = new ProcessStartInfo(path);
                psi.WorkingDirectory = Path.GetDirectoryName(path);
                psi.UseShellExecute = false;
                game = Process.Start(psi);
            }
            catch (Exception ex)
            {
                Message(ex.Message);
                return;
            }
            // Stay alive (hidden) until the game closes, so Steam keeps counting play time.
            Hide();
            Thread t = new Thread(WaitForGame);
            t.IsBackground = true;
            t.Start();
        }

        void WaitForGame()
        {
            try { if (game != null) game.WaitForExit(); } catch { }
            try { BeginInvoke((MethodInvoker)delegate { Close(); }); } catch { }
        }

        void OpenSettings(object sender, EventArgs e)
        {
            using (SettingsForm f = new SettingsForm(lang == Lang.English, iniPath)) f.ShowDialog(this);
        }

        void OpenReadme(object sender, EventArgs e)
        {
            if (lang == Lang.English)
            {
                string en = ReadIni("ReadmeEN", "README_EN.txt");
                if (File.Exists(Path.Combine(baseDir, en))) { OpenFile(en); return; }
            }
            OpenFile("Readme.txt");
        }

        void OpenFile(string name)
        {
            string path = Path.Combine(baseDir, name);
            if (!File.Exists(path))
            {
                Message(lang == Lang.English
                    ? "File not found:\n" + path
                    : "ファイルが見つかりません。\n" + path);
                return;
            }
            Shell(path);
        }

        void OpenUrl(string url) { Shell(url); }

        void Shell(string target)
        {
            try
            {
                ProcessStartInfo psi = new ProcessStartInfo(target);
                psi.UseShellExecute = true;
                Process.Start(psi);
            }
            catch (Exception ex) { Message(ex.Message); }
        }

        void Message(string text)
        {
            MessageBox.Show(this, text, Text, MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
    }

    // Startup settings (display, screen mode, window size, sound, movies): the same registry values as Koei's own
    // settings window. Its "network" page is left out, since the online services have ended.
    sealed class SettingsForm : Form
    {
        const string KEY = @"Software\KoeiTecmo\35th\San12WPK";
        const int MinW = 1024, MinH = 576, MaxW = 1920, MaxH = 1200;

        [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
        struct DEVMODE
        {
            [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string dmDeviceName;
            public short dmSpecVersion, dmDriverVersion, dmSize, dmDriverExtra;
            public int dmFields, dmPositionX, dmPositionY, dmDisplayOrientation, dmDisplayFixedOutput;
            public short dmColor, dmDuplex, dmYResolution, dmTTOption, dmCollate;
            [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string dmFormName;
            public short dmLogPixels;
            public int dmBitsPerPel, dmPelsWidth, dmPelsHeight, dmDisplayFlags, dmDisplayFrequency;
            public int dmICMMethod, dmICMIntent, dmMediaType, dmDitherType, dmReserved1, dmReserved2, dmPanningWidth, dmPanningHeight;
        }
        [StructLayout(LayoutKind.Sequential)] struct RECT { public int L, T, R, B; }
        [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern bool EnumDisplaySettingsW(string dev, int n, ref DEVMODE m);
        [DllImport("user32.dll")] static extern bool AdjustWindowRectEx(ref RECT r, uint style, bool menu, uint ex);

        readonly ComboBox display = new ComboBox(), full = new ComboBox(), window = new ComboBox();
        readonly RadioButton isFull = new RadioButton(), isWindow = new RadioButton();
        readonly RadioButton soundOn = new RadioButton(), soundOff = new RadioButton(), movieOn = new RadioButton(), movieOff = new RadioButton();
        readonly List<string> devices = new List<string>();
        readonly bool en;
        readonly Label note = new Label();      // English only: the English screens were laid out and tested at 1920 pixels wide
        readonly ComboBox graphics = new ComboBox(), audio = new ComboBox();    // English only: how RTK12_EN.dll shows the picture and plays the sound
        readonly string ini;
        int startW, startH;

        string T(string ja, string english) { return en ? english : ja; }

        public SettingsForm(bool english, string iniFile)
        {
            en = english; ini = iniFile;
            Text = T("起動環境設定", "Startup Settings");
            FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = MinimizeBox = false; ShowInTaskbar = false;
            StartPosition = FormStartPosition.CenterParent; AutoScaleMode = AutoScaleMode.None;
            Font = new Font(en ? "Tahoma" : "MS UI Gothic", en ? 8.25f : 9f);
            ClientSize = new Size(390, en ? 366 : 222);

            Caption(T("ディスプレイ", "Display"), 18);
            Combo(display, this, 120, 15, 250);
            Panel p = Group(48, 58);
            Caption(T("画面モード", "Screen mode"), 52);
            Radio(isFull, p, T("フルスクリーン", "Full screen"), 0, 2, 110); Combo(full, p, 115, 0, 135);
            Radio(isWindow, p, T("ウィンドウ", "Window"), 0, 30, 110); Combo(window, p, 115, 28, 135);
            p = Group(112, 26); Caption(T("サウンド", "Sound"), 116);
            Radio(soundOn, p, T("オン", "On"), 0, 2, 110); Radio(soundOff, p, T("オフ", "Off"), 115, 2, 110);
            p = Group(144, 26); Caption(T("ムービー", "Movies"), 148);
            Radio(movieOn, p, T("オン", "On"), 0, 2, 110); Radio(movieOff, p, T("オフ", "Off"), 115, 2, 110);

            if (en)
            {
                GroupBox g = new GroupBox(); g.Text = "Output (English version only)"; g.SetBounds(10, 178, 370, 88); Controls.Add(g);
                Label a = new Label(), b = new Label(); a.Text = "Graphics output"; b.Text = "Audio output";
                a.SetBounds(8, 26, 98, 18); b.SetBounds(8, 56, 98, 18); g.Controls.Add(a); g.Controls.Add(b);
                Combo(graphics, g, 110, 22, 250); Combo(audio, g, 110, 52, 250);
                graphics.Items.AddRange(new object[] { "Direct3D 11 - overlays, recording", "Direct3D 9", "Classic Windows (GDI)" });
                audio.Items.AddRange(new object[] { "Direct - clean while recording", "Normal - with Windows sound effects" });
                note.SetBounds(18, 276, 354, 44); Controls.Add(note);
            }
            Button reset = Push(T("初期化", "Defaults"), 18), ok = Push(T("決定", "OK"), 200), cancel = Push(T("中止", "Cancel"), 290);
            reset.Click += delegate { Defaults(); };
            ok.Click += delegate { Save(); DialogResult = DialogResult.OK; };
            cancel.DialogResult = DialogResult.Cancel;
            AcceptButton = ok; CancelButton = cancel;

            foreach (Screen s in Screen.AllScreens)
            {
                string d = s.DeviceName; int z = d.IndexOf('\0'); if (z >= 0) d = d.Substring(0, z);
                devices.Add(d);
                string n = d.Replace(@"\\.\DISPLAY", "");
                display.Items.Add(T("識別番号", "Display ") + n + (s.Primary ? T("（メイン）", " (main)") : ""));
            }
            EventHandler mode = delegate { full.Enabled = isFull.Checked; window.Enabled = isWindow.Checked; Note(); };
            isFull.CheckedChanged += mode; isWindow.CheckedChanged += mode;
            Read();
            display.SelectedIndexChanged += delegate { Sizes(); Note(); };
            full.SelectedIndexChanged += delegate { Note(); }; window.SelectedIndexChanged += delegate { Note(); };
            mode(null, null);
        }

        void Note()
        {
            string size = (isFull.Checked ? full : window).SelectedItem as string;
            bool tested = size != null && size.StartsWith("1920x");
            note.ForeColor = tested ? SystemColors.GrayText : Color.Firebrick;
            note.Text = tested ? "The English version was tested at this width (1920 pixels)."
                : "Warning: the English version was only tested in full screen at sizes 1920 pixels wide (1920x1080, 1920x1200). At other sizes, text may be cut off or overlap.";
        }

        void Caption(string t, int y) { Label l = new Label(); l.Text = t; l.SetBounds(18, y, 98, 22); Controls.Add(l); }
        Panel Group(int y, int h) { Panel p = new Panel(); p.SetBounds(120, y, 255, h); Controls.Add(p); return p; }
        static void Combo(ComboBox c, Control parent, int x, int y, int w) { c.DropDownStyle = ComboBoxStyle.DropDownList; c.SetBounds(x, y, w, 21); parent.Controls.Add(c); }
        static void Radio(RadioButton r, Control parent, string t, int x, int y, int w) { r.Text = t; r.SetBounds(x, y, w, 18); parent.Controls.Add(r); }
        Button Push(string t, int x) { Button b = new Button(); b.Text = t; b.SetBounds(x, en ? 330 : 186, 82, 25); Controls.Add(b); return b; }

        static int Num(RegistryKey k, string name, int def)
        {
            object v = k == null ? null : k.GetValue(name);
            return v is int ? (int)v : def;
        }

        void Read()
        {
            using (RegistryKey k = Registry.CurrentUser.OpenSubKey(KEY))
            {
                int i = devices.IndexOf(k == null ? "" : (k.GetValue("DisplayName") as string ?? ""));
                if (devices.Count > 0) display.SelectedIndex = i < 0 ? 0 : i;
                startW = Num(k, "WindowSizeX", 0); startH = Num(k, "WindowSizeY", 0);
                (Num(k, "ScreenMode", 1) != 0 ? isFull : isWindow).Checked = true;
                (Num(k, "SoundMode", 0) == 0 ? soundOn : soundOff).Checked = true;      // 0 = on
                (Num(k, "MovieMode", 0) == 0 ? movieOn : movieOff).Checked = true;
            }
            if (en)
            {
                int d = Out("Direct3D");
                graphics.SelectedIndex = d == 0 ? 2 : d == 2 ? 1 : 0;
                audio.SelectedIndex = Out("SoundRaw") == 0 ? 1 : 0;
            }
            Sizes();
        }

        int Out(string key)
        {
            StringBuilder sb = new StringBuilder(32); int v;
            Native.GetPrivateProfileString("Output", key, "1", sb, (uint)sb.Capacity, ini);
            return int.TryParse(sb.ToString().Trim(), out v) ? v : 1;
        }

        void Defaults()
        {
            for (int i = 0; i < devices.Count; i++) if (Screen.AllScreens[i].Primary) display.SelectedIndex = i;
            isFull.Checked = soundOn.Checked = movieOn.Checked = true;
            startW = startH = 0; Sizes();
            if (en) graphics.SelectedIndex = audio.SelectedIndex = 0;
        }

        // the sizes the game accepts: 1024x576 to 1920x1200, between 5:4 and 16:9
        static bool Valid(int w, int h)
        {
            return w >= MinW && h >= MinH && w <= MaxW && h <= MaxH && w <= (h * 160 / 9 + 9) / 10 && w * 4 >= h * 5;
        }

        void Sizes()
        {
            List<Size> modes = new List<Size>();
            string dev = display.SelectedIndex >= 0 ? devices[display.SelectedIndex] : null;
            DEVMODE m = new DEVMODE(); m.dmSize = (short)Marshal.SizeOf(typeof(DEVMODE));
            for (int i = 0; EnumDisplaySettingsW(dev, i, ref m); i++)
            {
                Size s = new Size(m.dmPelsWidth, m.dmPelsHeight);
                if (Valid(s.Width, s.Height) && !modes.Contains(s)) modes.Add(s);
            }
            modes.Sort(delegate(Size a, Size b) { return a.Width != b.Width ? a.Width - b.Width : a.Height - b.Height; });
            Size desk = new Size(0, 0);
            foreach (Size s in modes) desk = new Size(Math.Max(desk.Width, s.Width), Math.Max(desk.Height, s.Height));
            List<Size> win = new List<Size>();
            List<Size> cand = new List<Size>(modes); cand.Insert(0, new Size(1280, 720)); cand.Insert(0, new Size(1024, 576));
            foreach (Size s in cand)
            {
                RECT r = new RECT(); r.R = s.Width; r.B = s.Height;
                AdjustWindowRectEx(ref r, 0x92CA0000, false, 0x40000);
                if (r.R - r.L <= desk.Width && r.B - r.T <= desk.Height && !win.Contains(s)) win.Add(s);
            }
            win.Sort(delegate(Size a, Size b) { return a.Width != b.Width ? a.Width - b.Width : a.Height - b.Height; });
            Fill(full, modes, modes.Count - 1); Fill(window, win, 0);
        }

        void Fill(ComboBox c, List<Size> l, int def)
        {
            c.Items.Clear(); int sel = def;
            for (int i = 0; i < l.Count; i++)
            {
                c.Items.Add(l[i].Width + "x" + l[i].Height);
                if (l[i].Width == startW && l[i].Height == startH) sel = i;
            }
            if (sel >= 0 && sel < l.Count) c.SelectedIndex = sel;
        }

        void Save()
        {
            try
            {
                using (RegistryKey k = Registry.CurrentUser.CreateSubKey(KEY))
                {
                    if (display.SelectedIndex >= 0) k.SetValue("DisplayName", devices[display.SelectedIndex], RegistryValueKind.String);
                    string size = (isFull.Checked ? full : window).SelectedItem as string;
                    if (size != null)
                    {
                        string[] wh = size.Split(new char[] { 'x' });
                        k.SetValue("WindowSizeX", int.Parse(wh[0]), RegistryValueKind.DWord);
                        k.SetValue("WindowSizeY", int.Parse(wh[1]), RegistryValueKind.DWord);
                    }
                    k.SetValue("ScreenMode", isFull.Checked ? 1 : 0, RegistryValueKind.DWord);
                    k.SetValue("SoundMode", soundOn.Checked ? 0 : 1, RegistryValueKind.DWord);
                    k.SetValue("MovieMode", movieOn.Checked ? 0 : 1, RegistryValueKind.DWord);
                }
                if (en && !(Native.WritePrivateProfileString("Output", "Direct3D", graphics.SelectedIndex == 2 ? "0" : graphics.SelectedIndex == 1 ? "2" : "1", ini) &&
                            Native.WritePrivateProfileString("Output", "SoundRaw", audio.SelectedIndex == 1 ? "0" : "1", ini)))
                    throw new Exception("The output settings could not be saved in " + Path.GetFileName(ini) + ".");
            }
            catch (Exception ex) { MessageBox.Show(this, ex.Message, Text, MessageBoxButtons.OK, MessageBoxIcon.Warning); }
        }
    }

    static class Program
    {
        [STAThread]
        static void Main(string[] args)
        {
            // Steam passes the original command (%command%) as arguments; they are ignored.
            bool created;
            using (Mutex m = new Mutex(true, "San12WPK_EN_Launcher_SingleInstance", out created))
            {
                if (!created) return;
                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);
                Application.Run(new LauncherForm());
            }
        }
    }
}
