<?php
// Call Tesseract from PHP. escapeshellarg and timeout are not optional: the file name may come
// from a user and a huge image can hang for minutes. Run it in a background queue for uploads.
function ocr_image(string $path, string $lang = 'ara+eng'): string
{
    $cmd = 'timeout 60 tesseract ' . escapeshellarg($path) . ' - -l ' . escapeshellarg($lang) . ' 2>/dev/null';
    $text = (string) shell_exec($cmd);
    // ara+eng wraps English words in U+200E ... U+200F: invisible, but they break search
    return trim((string) preg_replace('/[\x{061C}\x{200B}-\x{200F}\x{202A}-\x{202E}\x{2066}-\x{2069}\x{FEFF}]/u', '', $text));
}

// With the preprocessing (upscale small text, deskew), call the Python tool instead:
function ocr_image_prepared(string $path): string
{
    $cmd = 'timeout 120 python3 ' . escapeshellarg(__DIR__ . '/../arocr.py') . ' ' . escapeshellarg($path) . ' 2>/dev/null';
    return trim((string) shell_exec($cmd));
}

if (PHP_SAPI === 'cli' && isset($argv[1])) {
    echo ocr_image($argv[1]), "\n";
}
