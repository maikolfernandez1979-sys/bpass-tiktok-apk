# El puente de JavaScript no se puede renombrar ni quitar
-keepattributes JavascriptInterface
-keepclassmembers class * {
    @android.webkit.JavascriptInterface <methods>;
}
