using System;
using System.Drawing;
using System.IO;
using System.Windows.Forms;
using Microsoft.Web.WebView2.WinForms;
using Microsoft.Web.WebView2.Core;

class Desktop : Form {
    [STAThread]
    static void Main() {
        Application.EnableVisualStyles();
        Application.Run(new Desktop());
    }

    Desktop() {
        Text = "Пакетик";
        Icon = System.Drawing.Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        Size = new Size(760, 820);
        MinimumSize = new Size(360, 440);
        StartPosition = FormStartPosition.CenterScreen;
        var view = new WebView2 { Dock = DockStyle.Fill };
        Controls.Add(view);
        Shown += async (sender, args) => {
            try {
                string data = Path.Combine(Environment.GetFolderPath(
                    Environment.SpecialFolder.LocalApplicationData), "Paketyk", "Profile");
                var env = await CoreWebView2Environment.CreateAsync(null, data);
                await view.EnsureCoreWebView2Async(env);
                string page = new Uri(Path.Combine(Application.StartupPath, "index.html")).AbsoluteUri;
                view.CoreWebView2.NavigationStarting += (s,e) => e.Cancel = e.Uri != page;
                view.CoreWebView2.NewWindowRequested += (s,e) => e.Handled = true;
                view.CoreWebView2.Navigate(page);
            } catch (Exception ex) {
                MessageBox.Show("Перевірте Microsoft Edge WebView2 Runtime. " + ex.Message, Text);
                Close();
            }
        };
    }
}
