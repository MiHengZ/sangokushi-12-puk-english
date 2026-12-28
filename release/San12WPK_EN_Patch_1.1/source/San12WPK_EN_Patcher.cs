// San12WPK_EN_Patcher.cs
// Installs the English patch for Sangokushi 12 with Power Up Kit (Steam).
//
// Everything English is built on the player's PC from the player's own game files:
//  - San12WPK_EN.exe: SteamStub DRM removed from a copy of San12WPK.exe, then San12WPK_EN.patch applied
//  - PK\EN\: English messages and scenarios, built from PK\Msg and PK\Scenario
//  - RTK12_EN.dat: English versions of the pictures that contain text, built from resfiles_*.bin
// The patch file holds only "copy these bytes from your file" instructions and our own new data.
// No original game file is modified; only San12WPK_EN.exe reads the files above.
//
// Build: csc /target:winexe /out:San12WPK_EN_Patcher.exe San12WPK_EN_Patcher.cs  (see build_release.bat)

using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

namespace San12Patcher
{
    // ------------------------------------------------------------------ patch file
    sealed class PatchFile
    {
        public const string Magic = "RTK12PA1";
        public string Version;
        public byte[] ExeSha;
        public List<Entry> Files = new List<Entry>();
        public List<Pic> Pics = new List<Pic>();

        public sealed class Op { public bool Add; public long Offset; public long Length; public byte[] Data; }
        public sealed class Entry
        {
            public string Target, Source;
            public byte[] SourceSha, TargetSha;
            public long TargetSize;
            public List<Op> Ops;
        }
        public sealed class Pic               // one entry of a resfiles_*.bin archive
        {
            public long SourceSize; public byte[] SourceSha;
            public bool Lzp;                  // Ops work on the decompressed data
            public long TargetSize; public byte[] TargetSha;
            public List<Op> Ops;
        }

        public static PatchFile Load(string path) { return Load(path, true); }
        public static PatchFile Load(string path, bool all)
        {
            PatchFile p = new PatchFile();
            using (FileStream f = File.OpenRead(path))
            {
                if (Encoding.ASCII.GetString(ReadBytes(f, 8)) != Magic) throw new Exception("Not a patch file: " + path);
                using (Stream body = new BufferedStream(new DeflateStream(f, CompressionMode.Decompress), 1 << 16))
                {
                    p.Version = ReadStr(body);
                    if (!all) return p;
                    p.ExeSha = ReadBytes(body, 32);
                    long n = ReadVar(body);
                    for (long i = 0; i < n; i++)
                    {
                        Entry e = new Entry();
                        e.Target = ReadStr(body); e.Source = ReadStr(body);
                        e.SourceSha = ReadBytes(body, 32); e.TargetSize = ReadVar(body); e.TargetSha = ReadBytes(body, 32);
                        e.Ops = ReadOps(body);
                        p.Files.Add(e);
                    }
                    n = ReadVar(body);
                    for (long i = 0; i < n; i++)
                    {
                        Pic e = new Pic();
                        e.SourceSize = ReadVar(body); e.SourceSha = ReadBytes(body, 32); e.Lzp = ReadVar(body) == 1;
                        e.TargetSize = ReadVar(body); e.TargetSha = ReadBytes(body, 32);
                        e.Ops = ReadOps(body);
                        p.Pics.Add(e);
                    }
                }
            }
            return p;
        }

        static List<Op> ReadOps(Stream s)
        {
            List<Op> ops = new List<Op>();
            long n = ReadVar(s);
            for (long i = 0; i < n; i++)
            {
                Op o = new Op();
                if (ReadVar(s) == 0) { o.Offset = ReadVar(s); o.Length = ReadVar(s); }
                else { o.Add = true; o.Length = ReadVar(s); o.Data = ReadBytes(s, (int)o.Length); }
                ops.Add(o);
            }
            return ops;
        }

        static long ReadVar(Stream s)
        {
            long n = 0; int shift = 0;
            while (true)
            {
                int b = s.ReadByte();
                if (b < 0) throw new EndOfStreamException();
                n |= (long)(b & 0x7F) << shift; shift += 7;
                if (b < 0x80) return n;
            }
        }

        static byte[] ReadBytes(Stream s, int n)
        {
            byte[] b = new byte[n]; int got = 0;
            while (got < n) { int r = s.Read(b, got, n - got); if (r <= 0) throw new EndOfStreamException(); got += r; }
            return b;
        }

        static string ReadStr(Stream s) { return Encoding.UTF8.GetString(ReadBytes(s, (int)ReadVar(s))); }

        public static byte[] Apply(byte[] src, List<Op> ops)
        {
            MemoryStream o = new MemoryStream();
            foreach (Op op in ops)
            {
                if (op.Add) o.Write(op.Data, 0, op.Data.Length);
                else
                {
                    if (op.Offset < 0 || op.Offset + op.Length > src.Length) throw new Exception("Patch refers outside the source file.");
                    o.Write(src, (int)op.Offset, (int)op.Length);
                }
            }
            return o.ToArray();
        }
    }

    // ------------------------------------------------------------------ Koei LZP2 compression (as tools/lzp.py)
    static class Lzp
    {
        public static bool Is(byte[] d) { return d.Length > 16 && d[0] == 'L' && d[1] == 'Z' && d[2] == 'P' && d[3] == '2'; }

        public static byte[] Decode(byte[] d)
        {
            int n = BitConverter.ToInt32(d, 8), end = Math.Min(d.Length, 16 + BitConverter.ToInt32(d, 12)), i = 16, p = 0;
            byte[] o = new byte[n];
            while (i < end && p < n)
            {
                int t = d[i];
                if (t == 0) break;
                if (t < 0x40) { Buffer.BlockCopy(d, i + 1, o, p, t); p += t; i += 1 + t; }
                else if (t < 0x80)
                {
                    int len = (((t & 0x3F) << 8) | d[i + 1]) + 4; byte v = d[i + 2]; i += 3;
                    if (v == 0) p += len; else while (len-- > 0) o[p++] = v;
                }
                else
                {
                    int len = ((t >> 3) & 15) + 3, off = (((t & 7) << 8) | d[i + 1]) + 1; i += 2;
                    while (len-- > 0) { o[p] = o[p - off]; p++; }
                }
            }
            if (p != n) throw new Exception("Damaged picture data.");
            return o;
        }

        public static byte[] Encode(byte[] s)
        {
            int n = s.Length, i = 0, lit = 0;
            MemoryStream o = new MemoryStream(n / 4 + 64);
            o.Write(Encoding.ASCII.GetBytes("LZP2"), 0, 4); o.Write(BitConverter.GetBytes(1.01f), 0, 4);
            o.Write(BitConverter.GetBytes(n), 0, 4); o.Write(new byte[4], 0, 4);
            int[] head = new int[1 << 16], prev = new int[2048];
            for (int k = 0; k < head.Length; k++) head[k] = -1;
            while (i < n)
            {
                int r = 1; byte c = s[i];
                while (i + r < n && s[i + r] == c && r < 0x3FFF + 4) r++;
                if (r >= 8)
                {
                    Literals(o, s, lit, i); int L = r - 4;
                    o.WriteByte((byte)(0x40 | (L >> 8))); o.WriteByte((byte)L); o.WriteByte(c);
                    int stop = i + r;
                    for (int p = Math.Max(i, stop - 32); p < stop; p++) Add(s, p, head, prev);
                    i = stop; lit = i; continue;
                }
                int best = 0, bo = 0;
                if (i + 3 <= n)
                {
                    int p = head[Key(s, i)], tries = 48;
                    while (p >= 0 && i - p <= 2048 && tries-- > 0)
                    {
                        int L = 0;
                        while (L < 18 && i + L < n && s[p + L] == s[i + L]) L++;
                        if (L > best) { best = L; bo = i - p; if (L == 18) break; }
                        int q = prev[p & 2047];
                        if (q >= p) break;
                        p = q;
                    }
                }
                if (best >= 3)
                {
                    Literals(o, s, lit, i);
                    o.WriteByte((byte)(0x80 | ((best - 3) << 3) | ((bo - 1) >> 8))); o.WriteByte((byte)(bo - 1));
                    for (int k = 0; k < best; k++) Add(s, i + k, head, prev);
                    i += best; lit = i;
                }
                else { Add(s, i, head, prev); i++; }
            }
            Literals(o, s, lit, n); o.WriteByte(0);
            byte[] res = o.ToArray(); BitConverter.GetBytes(res.Length - 16).CopyTo(res, 12);
            return res;
        }

        static int Key(byte[] s, int p) { return ((s[p] * 0x9E5F + s[p + 1]) * 0x9E5F + s[p + 2]) & 0xFFFF; }
        static void Add(byte[] s, int p, int[] head, int[] prev)
        {
            if (p + 3 > s.Length) return;
            int k = Key(s, p); prev[p & 2047] = head[k]; head[k] = p;
        }
        static void Literals(Stream o, byte[] s, int a, int b)
        {
            while (a < b) { int c = Math.Min(0x3F, b - a); o.WriteByte((byte)c); o.Write(s, a, c); a += c; }
        }
    }

    // ------------------------------------------------------------------ SteamStub 3.1 (x86) removal (as tools/unsteamstub.py)
    static class SteamStub
    {
        static uint U32(byte[] d, int p) { return BitConverter.ToUInt32(d, p); }

        public static byte[] Remove(byte[] exe)
        {
            byte[] d = (byte[])exe.Clone();
            int pe = (int)U32(d, 0x3C);
            int nsec = BitConverter.ToUInt16(d, pe + 6);
            int opt = pe + 24;
            int sec = opt + BitConverter.ToUInt16(d, pe + 20);
            uint ep = U32(d, opt + 16);
            int epOff = RvaToOff(d, sec, nsec, ep);
            if (epOff < 0xF0) throw new Exception("DRM header not found.");

            byte[] h = new byte[0xF0];
            Buffer.BlockCopy(d, epOff - 0xF0, h, 0, 0xF0);
            uint key = U32(h, 0);
            for (int x = 4; x < 0xF0; x += 4)
            {
                uint v = U32(h, x);
                BitConverter.GetBytes(v ^ key).CopyTo(h, x);
                key = v;
            }
            if (U32(h, 4) != 0xC0DEC0DF) throw new Exception("Unknown DRM version (expected SteamStub 3.1).");
            uint oep = U32(h, 0x20);
            uint codeVa = U32(h, 0x48);
            byte[] aesKey = new byte[32]; Buffer.BlockCopy(h, 0x58, aesKey, 0, 32);
            byte[] iv = new byte[16]; Buffer.BlockCopy(h, 0x78, iv, 0, 16);
            byte[] stolen = new byte[16]; Buffer.BlockCopy(h, 0x88, stolen, 0, 16);

            int raw = -1, rsize = 0;
            for (int i = 0; i < nsec; i++)
            {
                int s = sec + 40 * i;
                if (U32(d, s + 12) == codeVa) { rsize = (int)U32(d, s + 16); raw = (int)U32(d, s + 20); }
            }
            if (raw < 0) throw new Exception("Code section not found.");

            byte[] ivd;
            using (Aes a = new AesManaged())
            {
                a.Key = aesKey; a.Mode = CipherMode.ECB; a.Padding = PaddingMode.None;
                using (ICryptoTransform t = a.CreateDecryptor()) ivd = t.TransformFinalBlock(iv, 0, 16);
            }
            int total = (16 + rsize) / 16 * 16;
            byte[] enc = new byte[total];
            Buffer.BlockCopy(stolen, 0, enc, 0, 16);
            Buffer.BlockCopy(d, raw, enc, 16, total - 16);
            byte[] dec;
            using (Aes a = new AesManaged())
            {
                a.Key = aesKey; a.IV = ivd; a.Mode = CipherMode.CBC; a.Padding = PaddingMode.None;
                using (ICryptoTransform t = a.CreateDecryptor()) dec = t.TransformFinalBlock(enc, 0, total);
            }
            int copy = Math.Min(rsize, dec.Length);
            Buffer.BlockCopy(dec, 0, d, raw, copy);
            for (int i = copy; i < rsize; i++) d[raw + i] = 0;
            BitConverter.GetBytes(oep).CopyTo(d, opt + 16);
            return d;
        }

        static int RvaToOff(byte[] d, int sec, int nsec, uint rva)
        {
            for (int i = 0; i < nsec; i++)
            {
                int s = sec + 40 * i;
                uint vs = U32(d, s + 8), va = U32(d, s + 12), rs = U32(d, s + 16), ra = U32(d, s + 20);
                if (rva >= va && rva < va + Math.Max(vs, rs)) return (int)(rva - va + ra);
            }
            throw new Exception("Entry point outside the sections.");
        }
    }

    // ------------------------------------------------------------------ installer
    static class Installer
    {
        public const string PatchName = "San12WPK_EN.patch";
        public const string LauncherName = "San12WPK_EN_Launcher.exe";
        public const string ReadmeName = "README_EN.txt";
        public static readonly string[] Extra = { LauncherName, ReadmeName };
        public static readonly string[] Generated = { "San12WPK_EN_Launcher.ini", "RTK12_EN.log" };
        public const string DataName = "RTK12_EN.dat";
        // the archives in the order of the game's own table
        static readonly string[] Archives = { "resfiles_00.bin", "resfiles_01.bin", "resfiles_05_pk.bin", "resfiles_addkao00_pk.bin", "resfiles_20_pk.bin",
            "resfiles_23_pk.bin", "resfiles_addkao20_pk.bin", "resfiles_02.bin", "resfiles_03.bin", "resfiles_04.bin", "resfiles_10_pk.bin",
            "resfiles_24_pk.bin", "resfiles_25_pk.bin", "resfiles_addkao21_pk.bin", "resfiles_additem20_pk.bin", "resfiles_spkao0_pk.bin", "resfiles_spitem0_pk.bin" };

        public static string Hex(byte[] b) { StringBuilder s = new StringBuilder(); foreach (byte x in b) s.Append(x.ToString("x2")); return s.ToString(); }
        public static byte[] Sha(byte[] b) { using (SHA256 h = SHA256.Create()) return h.ComputeHash(b); }
        static bool Same(byte[] a, byte[] b) { if (a.Length != b.Length) return false; for (int i = 0; i < a.Length; i++) if (a[i] != b[i]) return false; return true; }

        public static string FindFile(string dir, string name)
        {
            foreach (string part in name.Split(new char[] { '\\' }))
            {
                string hit = null;
                if (Directory.Exists(dir))
                    foreach (string f in Directory.GetFileSystemEntries(dir))
                        if (string.Equals(Path.GetFileName(f), part, StringComparison.OrdinalIgnoreCase)) { hit = f; break; }
                if (hit == null) return null;
                dir = hit;
            }
            return dir;
        }
        static string Local(string game, string name) { return Path.Combine(game, name.Replace('\\', Path.DirectorySeparatorChar)); }

        // an entry of a resfiles_*.bin archive
        sealed class Slot { public int Archive, Index; public long Offset, Size; }

        // RTK12_EN.dat: 'R12E', count, 0, 0; count x (archive, entry, offset, size); data. Table must fit in 4096 bytes.
        static void BuildPictures(PatchFile p, string game, string target, Action<string> log)
        {
            Dictionary<long, List<PatchFile.Pic>> bySize = new Dictionary<long, List<PatchFile.Pic>>();
            foreach (PatchFile.Pic x in p.Pics)
            {
                List<PatchFile.Pic> l;
                if (!bySize.TryGetValue(x.SourceSize, out l)) { l = new List<PatchFile.Pic>(); bySize[x.SourceSize] = l; }
                l.Add(x);
            }
            Dictionary<PatchFile.Pic, List<Slot>> found = new Dictionary<PatchFile.Pic, List<Slot>>();
            FileStream[] arc = new FileStream[Archives.Length];
            try
            {
                int total = 0;
                for (int a = 0; a < Archives.Length; a++)
                {
                    string path = FindFile(game, Archives[a]);
                    if (path == null) continue;
                    FileStream f = arc[a] = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite);
                    byte[] h = Read(f, 0, 16);
                    if (Encoding.ASCII.GetString(h, 0, 4) != "LINK") continue;
                    int n = BitConverter.ToInt32(h, 4);
                    byte[] t = Read(f, 16, 8 * n);
                    for (int k = 0; k < n; k++)
                    {
                        Slot s = new Slot(); s.Archive = a; s.Index = k;
                        s.Offset = BitConverter.ToUInt32(t, 8 * k); s.Size = BitConverter.ToUInt32(t, 8 * k + 4);
                        List<PatchFile.Pic> l;
                        if (!bySize.TryGetValue(s.Size, out l)) continue;
                        byte[] sha = Sha(Read(f, s.Offset, (int)s.Size));
                        foreach (PatchFile.Pic x in l)
                            if (Same(sha, x.SourceSha))
                            {
                                List<Slot> sl;
                                if (!found.TryGetValue(x, out sl)) { sl = new List<Slot>(); found[x] = sl; }
                                sl.Add(s); total++; break;
                            }
                    }
                }
                if (found.Count != p.Pics.Count)
                    throw new Exception((p.Pics.Count - found.Count) + " of " + p.Pics.Count + " pictures in the resfiles_*.bin files differ from the Steam version.\r\n" +
                                        "Use Steam's \"Verify integrity of game files\" and try again.");
                if (total > 255) throw new Exception("Too many pictures.");
                using (FileStream o = new FileStream(target, FileMode.Create, FileAccess.ReadWrite))
                {
                    byte[] table = new byte[4096];
                    Encoding.ASCII.GetBytes("R12E").CopyTo(table, 0); BitConverter.GetBytes(total).CopyTo(table, 4);
                    o.Write(table, 0, table.Length);
                    int row = 0, done = 0;
                    foreach (PatchFile.Pic x in p.Pics)
                    {
                        Slot s = found[x][0];
                        byte[] src = Read(arc[s.Archive], s.Offset, (int)s.Size);
                        byte[] res = PatchFile.Apply(x.Lzp ? Lzp.Decode(src) : src, x.Ops);
                        if (res.Length != x.TargetSize || !Same(Sha(res), x.TargetSha)) throw new Exception("A picture could not be rebuilt correctly.");
                        if (x.Lzp)
                        {
                            byte[] c = Lzp.Encode(res);
                            if (!Same(Lzp.Decode(c), res)) throw new Exception("A picture could not be compressed correctly.");
                            res = c;
                        }
                        while (o.Position % 16 != 0) o.WriteByte(0);
                        foreach (Slot z in found[x])
                        {
                            int q = 16 + 16 * row++;
                            BitConverter.GetBytes(z.Archive).CopyTo(table, q); BitConverter.GetBytes(z.Index).CopyTo(table, q + 4);
                            BitConverter.GetBytes((int)o.Position).CopyTo(table, q + 8); BitConverter.GetBytes(res.Length).CopyTo(table, q + 12);
                        }
                        o.Write(res, 0, res.Length);
                        if (++done % 25 == 0) log("  " + done + " of " + p.Pics.Count);
                    }
                    o.Position = 0; o.Write(table, 0, table.Length);
                }
                log("  " + p.Pics.Count + " pictures  OK");
            }
            finally { foreach (FileStream f in arc) if (f != null) f.Close(); }
        }

        static byte[] Read(FileStream f, long pos, int n)
        {
            byte[] b = new byte[n]; f.Position = pos; int got = 0;
            while (got < n) { int r = f.Read(b, got, n - got); if (r <= 0) throw new Exception(Path.GetFileName(f.Name) + " is damaged."); got += r; }
            return b;
        }

        public static void Install(string game, string here, Action<string> log)
        {
            PatchFile p = PatchFile.Load(Path.Combine(here, PatchName));
            log("English Patch " + p.Version);
            string exePath = FindFile(game, "San12WPK.exe");
            if (exePath == null) throw new Exception("San12WPK.exe was not found in this folder.");
            if (Directory.GetFiles(game, "*.rtk12bak").Length > 0)
                throw new Exception("An old test version of the English patch is still installed in the Japanese game files.\r\n" +
                                    "Run RTK12_dev\\uninstall.bat in the game folder first, then press Install again. Nothing was changed.");
            byte[] exe = File.ReadAllBytes(exePath);
            if (!Same(Sha(exe), p.ExeSha))
                throw new Exception("San12WPK.exe is not the Steam version this patch was made for.\r\n" +
                                    "If Steam updated the game, please look for a newer patch. Nothing was changed.");
            log("San12WPK.exe: Steam version found.");

            // build everything in memory first, write only when all results check out
            Dictionary<string, byte[]> sources = new Dictionary<string, byte[]>(StringComparer.OrdinalIgnoreCase);
            List<KeyValuePair<string, byte[]>> results = new List<KeyValuePair<string, byte[]>>();
            foreach (PatchFile.Entry e in p.Files)
            {
                byte[] src;
                if (!sources.TryGetValue(e.Source, out src))
                {
                    if (string.Equals(e.Source, "San12WPK.exe", StringComparison.OrdinalIgnoreCase))
                    {
                        log("Removing the DRM from a copy of San12WPK.exe...");
                        src = SteamStub.Remove(exe);
                    }
                    else
                    {
                        string sp = FindFile(game, e.Source);
                        if (sp == null) throw new Exception(e.Source + " was not found in the game folder. Nothing was changed.");
                        src = File.ReadAllBytes(sp);
                    }
                    sources[e.Source] = src;
                }
                if (!Same(Sha(src), e.SourceSha))
                    throw new Exception(e.Source + " differs from the Steam version (modified or damaged file?).\r\n" +
                                        "Use Steam's \"Verify integrity of game files\" and try again. Nothing was changed.");
                byte[] outb = PatchFile.Apply(src, e.Ops);
                byte[] h = Sha(outb);
                if (outb.Length != e.TargetSize || !Same(h, e.TargetSha))
                    throw new Exception(e.Target + ": the result does not match the expected file. Nothing was changed.");
                log(e.Target + "  OK  (" + Hex(h).Substring(0, 16) + ")");
                results.Add(new KeyValuePair<string, byte[]>(e.Target, outb));
            }

            log("Building the pictures (this takes a moment)...");
            string data = Path.Combine(game, DataName), tmp = data + ".tmp";
            try { BuildPictures(p, game, tmp, log); }
            catch { try { File.Delete(tmp); } catch { } throw; }

            foreach (KeyValuePair<string, byte[]> r in results)
            {
                string t = Local(game, r.Key);
                Directory.CreateDirectory(Path.GetDirectoryName(t));
                File.WriteAllBytes(t, r.Value);
            }
            if (File.Exists(data)) File.Delete(data);
            File.Move(tmp, data);
            foreach (string x in Extra)
            {
                string s = Path.Combine(here, x), dst = Path.Combine(game, x);
                if (string.Equals(Path.GetFullPath(s), Path.GetFullPath(dst), StringComparison.OrdinalIgnoreCase)) continue;
                if (File.Exists(s)) File.Copy(s, dst, true);
                else log("Note: " + x + " not found next to the patcher, skipped.");
            }
            log("Installed " + (results.Count + 1) + " files and the launcher.");
        }

        public static int Uninstall(string game, string here, Action<string> log)
        {
            List<string> names = new List<string>();
            try { foreach (PatchFile.Entry e in PatchFile.Load(Path.Combine(here, PatchName)).Files) names.Add(e.Target); }
            catch
            {
                names.Add("San12WPK_EN.exe");
            }
            bool sameFolder = string.Equals(Path.GetFullPath(game).TrimEnd(new char[] { '\\' }), Path.GetFullPath(here).TrimEnd(new char[] { '\\' }), StringComparison.OrdinalIgnoreCase);
            if (!sameFolder) names.AddRange(Extra);       // don't delete the patcher's own companions
            names.AddRange(Generated); names.Add(DataName);
            int n = 0;
            foreach (string name in names)
            {
                string f = FindFile(game, name);
                if (f == null) continue;
                File.Delete(f); n++; log("Deleted " + name);
            }
            string en = FindFile(game, "PK\\EN");
            if (en != null && Directory.GetFileSystemEntries(en).Length == 0) Directory.Delete(en);
            if (FindFile(game, "RTK12_EN_names.dat") != null) log("Kept RTK12_EN_names.dat (the long names you entered; your saves need it).");
            return n;
        }

        // Steam library folders that contain San12WPK
        public static string Detect(string here)
        {
            if (FindFile(here, "San12WPK.exe") != null) return here;
            List<string> roots = new List<string>();
            foreach (string key in new string[] { @"HKEY_CURRENT_USER\Software\Valve\Steam", @"HKEY_LOCAL_MACHINE\SOFTWARE\WOW6432Node\Valve\Steam", @"HKEY_LOCAL_MACHINE\SOFTWARE\Valve\Steam" })
            {
                foreach (string val in new string[] { "SteamPath", "InstallPath" })
                {
                    try { string v = Registry.GetValue(key, val, null) as string; if (!string.IsNullOrEmpty(v)) roots.Add(v.Replace('/', '\\')); }
                    catch { }
                }
            }
            List<string> libs = new List<string>();
            foreach (string r in roots)
            {
                libs.Add(r);
                string vdf = Path.Combine(r, @"steamapps\libraryfolders.vdf");
                if (!File.Exists(vdf)) continue;
                try
                {
                    foreach (string line in File.ReadAllLines(vdf))
                    {
                        string t = line.Trim();
                        if (!t.StartsWith("\"path\"", StringComparison.OrdinalIgnoreCase)) continue;
                        int a = t.IndexOf('"', 6), b = t.LastIndexOf('"');
                        if (a >= 0 && b > a) libs.Add(t.Substring(a + 1, b - a - 1).Replace(@"\\", @"\"));
                    }
                }
                catch { }
            }
            foreach (string l in libs)
            {
                string g = Path.Combine(l, @"steamapps\common\San12WPK");
                if (Directory.Exists(g) && FindFile(g, "San12WPK.exe") != null) return g;
            }
            return "";
        }
    }

    // ------------------------------------------------------------------ window
    sealed class PatcherForm : Form
    {
        readonly string here = AppDomain.CurrentDomain.BaseDirectory;
        readonly TextBox folder, logBox, optionBox;
        readonly Button browse, install, uninstall, close, copy;
        readonly Label optionLabel;

        public PatcherForm()
        {
            string version = "";
            try { version = " " + PatchFile.Load(Path.Combine(here, Installer.PatchName), false).Version; } catch { }
            Text = "Romance of the Three Kingdoms XII with Power Up Kit - English Patch" + version;
            FormBorderStyle = FormBorderStyle.FixedSingle; MaximizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            Font = new Font("Tahoma", 8.25f);
            ClientSize = new Size(600, 430);
            try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }

            Label l1 = new Label(); l1.Text = "Game folder (the folder that contains San12WPK.exe):";
            l1.SetBounds(12, 12, 576, 16); Controls.Add(l1);
            folder = new TextBox(); folder.SetBounds(12, 30, 490, 22); Controls.Add(folder);
            browse = new Button(); browse.Text = "Browse..."; browse.SetBounds(508, 29, 80, 24); Controls.Add(browse);
            browse.Click += delegate { Browse(); };

            install = new Button(); install.Text = "Install"; install.SetBounds(12, 62, 100, 28); Controls.Add(install);
            uninstall = new Button(); uninstall.Text = "Uninstall"; uninstall.SetBounds(118, 62, 100, 28); Controls.Add(uninstall);
            close = new Button(); close.Text = "Close"; close.SetBounds(488, 62, 100, 28); Controls.Add(close);
            install.Click += delegate { Run(true); };
            uninstall.Click += delegate { Run(false); };
            close.Click += delegate { Close(); };

            logBox = new TextBox(); logBox.Multiline = true; logBox.ReadOnly = true; logBox.ScrollBars = ScrollBars.Vertical;
            logBox.BackColor = SystemColors.Window; logBox.SetBounds(12, 100, 576, 220); Controls.Add(logBox);

            optionLabel = new Label(); optionLabel.SetBounds(12, 330, 576, 44);
            optionLabel.Text = "After installing: in Steam, right-click the game > Properties > General > Launch Options,\r\n" +
                               "and paste this line (it is copied to the clipboard). Clear it again to go back to the original launcher.";
            Controls.Add(optionLabel);
            optionBox = new TextBox(); optionBox.ReadOnly = true; optionBox.SetBounds(12, 378, 490, 22); Controls.Add(optionBox);
            copy = new Button(); copy.Text = "Copy"; copy.SetBounds(508, 377, 80, 24); Controls.Add(copy);
            copy.Click += delegate { CopyLine(); };
            optionLabel.Enabled = optionBox.Enabled = copy.Enabled = false;

            folder.Text = Installer.Detect(here);
            Log(folder.Text.Length > 0 ? "Game found: " + folder.Text : "The game folder was not found automatically. Use Browse... to choose it.");
            if (!File.Exists(Path.Combine(here, Installer.PatchName)))
                Log("Warning: " + Installer.PatchName + " must be in the same folder as this program.");
        }

        void Browse()
        {
            using (FolderBrowserDialog d = new FolderBrowserDialog())
            {
                d.Description = "Choose the San12WPK game folder (it contains San12WPK.exe).";
                if (Directory.Exists(folder.Text)) d.SelectedPath = folder.Text;
                if (d.ShowDialog(this) == DialogResult.OK) folder.Text = d.SelectedPath;
            }
        }

        void Log(string s)
        {
            if (InvokeRequired) { BeginInvoke((MethodInvoker)delegate { Log(s); }); return; }
            logBox.AppendText(s + "\r\n");
        }

        void Busy(bool b)
        {
            install.Enabled = uninstall.Enabled = browse.Enabled = close.Enabled = folder.Enabled = !b;
            UseWaitCursor = b;
        }

        void Run(bool doInstall)
        {
            string game = folder.Text.Trim();
            if (!Directory.Exists(game) || Installer.FindFile(game, "San12WPK.exe") == null)
            {
                MessageBox.Show(this, "San12WPK.exe was not found in this folder.", Text, MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }
            if (!doInstall && MessageBox.Show(this, "Remove the English patch files from this folder?\r\nThe original game files are not touched.",
                    Text, MessageBoxButtons.OKCancel, MessageBoxIcon.Question) != DialogResult.OK) return;
            Busy(true);
            Thread t = new Thread(delegate ()
            {
                string error = null; int removed = 0;
                try
                {
                    if (doInstall) Installer.Install(game, here, Log);
                    else removed = Installer.Uninstall(game, here, Log);
                }
                catch (Exception ex) { error = ex.Message; }
                BeginInvoke((MethodInvoker)delegate
                {
                    Busy(false);
                    if (error != null)
                    {
                        Log("Error: " + error);
                        MessageBox.Show(this, error, Text, MessageBoxButtons.OK, MessageBoxIcon.Error);
                    }
                    else if (doInstall) Done(game);
                    else
                    {
                        Log(removed + " files removed. Remember to clear the Launch Options in Steam.");
                        optionBox.Text = ""; optionLabel.Enabled = optionBox.Enabled = copy.Enabled = false;
                    }
                });
            });
            t.IsBackground = true;
            t.Start();
        }

        void Done(string game)
        {
            optionBox.Text = "\"" + Path.Combine(game, Installer.LauncherName) + "\" %command%";
            optionLabel.Enabled = optionBox.Enabled = copy.Enabled = true;
            CopyLine();
            Log("Done. The Launch Options line below is on the clipboard.");
            MessageBox.Show(this, "The English patch is installed.\r\n\r\nLast step: in Steam, right-click the game > Properties > General >\r\n" +
                "Launch Options, and paste the line (already copied to the clipboard).", Text, MessageBoxButtons.OK, MessageBoxIcon.Information);
        }

        void CopyLine()
        {
            if (optionBox.Text.Length == 0) return;
            try { Clipboard.SetText(optionBox.Text); } catch { }
        }
    }

    static class Program
    {
        [STAThread]
        static void Main()
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new PatcherForm());
        }
    }
}
