# 0003: PNG receipts are drawn in the browser

Date: 2026-12-20 · Status: accepted

The receipt is a normal React component. The download button converts it to a PNG with
`html-to-image`. The browser already renders Urdu (right-to-left, Nastaliq font) correctly,
which is hard to do on the server with Python image libraries. Fonts are bundled
locally (@fontsource), so it works offline. Only confirmed orders can be downloaded.
