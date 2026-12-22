pkgname=mousekeybind-omarchy
pkgver=${PKGVER:-0.1.0}
pkgrel=1
pkgdesc='Keyboard-driven click selector for Hyprland on Wayland'
arch=('x86_64')
url='https://github.com/artillerymans/MouseKeybind-omarchy'
license=('GPL-3.0-or-later')
options=('!debug')
depends=('hyprland' 'gtk4' 'gtk4-layer-shell' 'python>=3.11' 'python-cairo' 'python-gobject' 'wayland')
makedepends=('gcc' 'make' 'pkgconf')
source=("$pkgname-$pkgver.tar.gz::https://github.com/artillerymans/MouseKeybind-omarchy/archive/refs/tags/v$pkgver.tar.gz")
sha256sums=('SKIP')

prepare() {
    local source_dir
    source_dir=$(find "$srcdir" -mindepth 1 -maxdepth 1 -type d -print -quit)
    [[ -n $source_dir ]] || error 'source directory was not extracted'
    if [[ $source_dir != "$srcdir/$pkgname-$pkgver" ]]; then
        mv "$source_dir" "$srcdir/$pkgname-$pkgver"
    fi
}

build() {
    cd "$srcdir/$pkgname-$pkgver"
    make -C native
}

package() {
    local source_dir="$srcdir/$pkgname-$pkgver"
    local app_dir="$pkgdir/usr/lib/$pkgname"

    install -dm755 "$app_dir"
    cp -r "$source_dir/mousemaster_linux" "$app_dir/"
    install -Dm755 "$source_dir/native/libmousekeybind-pointer.so" \
        "$app_dir/native/libmousekeybind-pointer.so"

    install -Dm755 "$source_dir/packaging/mousekeybind-omarchy" \
        "$pkgdir/usr/bin/mousekeybind-omarchy"
    install -Dm644 "$source_dir/packaging/mousekeybind-omarchy.desktop" \
        "$pkgdir/usr/share/applications/mousekeybind-omarchy.desktop"
    install -Dm644 "$source_dir/packaging/mousekeybind-omarchy-settings.desktop" \
        "$pkgdir/usr/share/applications/mousekeybind-omarchy-settings.desktop"
    install -Dm644 "$source_dir/config.example.toml" \
        "$pkgdir/usr/share/doc/$pkgname/config.example.toml"
    install -Dm644 "$source_dir/LICENSE" \
        "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
}
