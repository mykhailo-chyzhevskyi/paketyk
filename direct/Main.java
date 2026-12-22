package ua.paketyk.team;
import android.app.Activity;
import android.os.Bundle;
import android.webkit.*;

public class Main extends Activity {
    private WebView page;
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        page = new WebView(this);
        WebSettings settings = page.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        page.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView w, WebResourceRequest r) {
                return true;
            }
        });
        setContentView(page);
        page.loadUrl("file:///android_asset/index.html");
    }
    @Override public void onBackPressed() {
        page.evaluateJavascript("(function(){var b=document.getElementById('back');" +
            "if(b&&document.querySelector('main.opened')){b.click();return true}return false})()", value -> {
                if (!"true".equals(value)) finish();
            });
    }
    @Override protected void onDestroy() {
        page.destroy();
        super.onDestroy();
    }
}
