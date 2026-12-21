// Adds a light/dark mode button, and "copy to clipboard" buttons to the samples.
(function () {
    'use strict';

    var root = document.documentElement;
    var themeKey = 'problemtools-theme';

    function setTheme(theme) {
        root.classList.remove('theme_light', 'theme_dark');
        root.classList.add('theme_' + theme);
    }

    // Restore the last choice right away, to avoid a flash of the wrong theme.
    // Without one, the theme follows the system setting. Storage may be blocked.
    try {
        var savedTheme = localStorage.getItem(themeKey);
        if (savedTheme === 'light' || savedTheme === 'dark') setTheme(savedTheme);
    } catch (error) { /* use the system setting */ }

    function isDark() {
        if (root.classList.contains('theme_dark')) return true;
        if (root.classList.contains('theme_light')) return false;
        return window.matchMedia('(prefers-color-scheme: dark)').matches;
    }

    function addThemeButton() {
        var button = document.createElement('button');
        button.type = 'button';
        button.className = 'theme-toggle';
        button.title = 'Switch between light and dark mode';
        button.setAttribute('aria-label', button.title);
        button.addEventListener('click', function () {
            var theme = isDark() ? 'light' : 'dark';
            setTheme(theme);
            try {
                localStorage.setItem(themeKey, theme);
            } catch (error) { /* the choice is just not remembered */ }
        });
        document.body.appendChild(button);
    }

    // Fallback for when the clipboard API is unavailable or denied
    function fallbackCopy(text) {
        var textArea = document.createElement('textarea');
        textArea.value = text;
        textArea.style.position = 'fixed';
        textArea.style.top = '0';
        textArea.style.left = '0';
        document.body.appendChild(textArea);
        textArea.select();
        var ok = document.execCommand('copy');
        document.body.removeChild(textArea);
        return ok ? Promise.resolve() : Promise.reject(new Error('copy failed'));
    }

    function copy(text) {
        if (!navigator.clipboard) return fallbackCopy(text);
        return navigator.clipboard.writeText(text).catch(function () { return fallbackCopy(text); });
    }

    document.addEventListener('DOMContentLoaded', function () {
        addThemeButton();
        document.querySelectorAll('.sample pre').forEach(function (pre) {
            var text = pre.textContent;
            var button = document.createElement('button');
            button.type = 'button';
            button.className = 'copy-to-clipboard';
            button.title = 'Copy to clipboard';
            button.setAttribute('aria-label', button.title);
            button.addEventListener('click', function () {
                copy(text).then(function () {
                    button.classList.add('copied');
                    setTimeout(function () { button.classList.remove('copied'); }, 1500);
                }).catch(function (error) {
                    console.error('Failed to copy to clipboard', error);
                });
            });
            pre.parentElement.appendChild(button);
        });
    });
})();
