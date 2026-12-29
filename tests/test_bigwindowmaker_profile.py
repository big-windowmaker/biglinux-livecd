"""Perfil "bigwindowmaker" do instalador: a identidade do Big WindowMaker.

Um perfil de verdade (não uma cópia feita no empacotamento): nome, endereços,
logomarca, ilustração de boas-vindas, apresentação e cores próprias. O
bigcommunity fica intacto.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

REPOSITORY = Path(__file__).resolve().parents[1]
PROFILES = REPOSITORY / "biglinux-livecd/usr/share/biglinux/calamares-profiles"
PROFILE = PROFILES / "bigwindowmaker"
BRANDING = PROFILE / "branding/bigwindowmaker"
COMMUNITY = PROFILES / "bigcommunity/branding/bigcommunity"


def branding() -> dict:
    return yaml.safe_load((BRANDING / "branding.desc").read_text(encoding="utf-8"))


def test_layout_resolve_profile_accepts() -> None:
    # usr/lib/biglinux-livecd/resolve-profile: settings.conf, profile.json,
    # modules/ e branding/, sem links.
    for name in ("settings.conf", "profile.json"):
        assert (PROFILE / name).is_file() and not (PROFILE / name).is_symlink()
    for name in ("modules", "branding", "branding/bigwindowmaker"):
        assert (PROFILE / name).is_dir() and not (PROFILE / name).is_symlink()
    assert not (PROFILE / "branding/bigcommunity").exists()


def test_names() -> None:
    profile = json.loads((PROFILE / "profile.json").read_text(encoding="utf-8"))
    assert profile["id"] == "bigwindowmaker"
    assert profile["display_name"] == "Big WindowMaker"
    assert profile["branding"] == "bigwindowmaker"
    assert (PROFILE / profile["wizard_logo"]).is_file()
    settings = yaml.safe_load((PROFILE / "settings.conf").read_text(encoding="utf-8"))
    assert settings["branding"] == "bigwindowmaker"
    desc = branding()
    assert desc["componentName"] == "bigwindowmaker"
    strings = desc["strings"]
    assert strings["productName"] == "Big WindowMaker"
    assert strings["shortProductName"] == "Big WindowMaker"
    # A pasta EFI é a primeira palavra do GRUB_DISTRIBUTOR ("Big WindowMaker"),
    # a mesma do install-grub nas atualizações.
    assert strings["bootloaderEntryName"] == "Big"
    for value in strings.values():
        assert "community" not in str(value).lower(), value
        assert "forum.biglinux" not in str(value), value


def test_artwork_is_big_windowmaker() -> None:
    # Os três desenhos pedidos são do Big WindowMaker, não os do BigCommunity.
    for name in ("logo.svg", "welcome-illustration.svg", "big-welcome.svg"):
        ours = (BRANDING / name).read_bytes()
        assert ours != (COMMUNITY / name).read_bytes(), name
        assert b"<svg" in ours and b"viewBox" in ours, name
    # A logomarca é a oficial, sem alteração do desenho (os vetores dela estão
    # nos três arquivos).
    logo = (BRANDING / "logo.svg").read_text(encoding="utf-8")
    paths = re.findall(r'\sd="([^"]+)"', logo)
    assert len(paths) == 2
    for name in ("welcome-illustration.svg", "big-welcome.svg"):
        text = (BRANDING / name).read_text(encoding="utf-8")
        for path in paths:
            assert path in text, name
    desc = branding()
    assert desc["images"]["productLogo"] == "logo.svg"
    assert desc["images"]["productWelcome"] == "welcome-illustration.svg"


def test_classic_slideshow_and_colors() -> None:
    desc = branding()
    assert desc["slideshow"] == "BigWindowMakerSlides.qml"
    assert (BRANDING / desc["slideshow"]).is_file()
    # Sem os jogos do BigCommunity.
    assert not (BRANDING / "BigPulse.qml").exists()
    assert not (BRANDING / "BigBlocks.qml").exists()
    style = desc["style"]
    assert style["SidebarBackground"].upper() == "#AEAAAE"


def test_installer_window_fits_between_the_docks() -> None:
    # 1024x768 menos o Dock e o Clip (64 px cada), o Dock com abas (114 px) e a
    # moldura da janela.
    window = re.search(
        r"#mainApp \{(.*?)\}",
        (BRANDING / "stylesheet.qss").read_text(encoding="utf-8"),
        re.DOTALL,
    )
    assert window is not None
    sizes = dict(re.findall(r"min-(width|height): (\d+)px", window[1]))
    assert int(sizes["width"]) <= 894
    assert int(sizes["height"]) <= 619


def test_no_bigcommunity_text_left() -> None:
    for path in BRANDING.rglob("*"):
        if path.suffix not in {".qml", ".qss", ".desc", ".js"}:
            continue
        text = path.read_text(encoding="utf-8")
        assert "BigCommunity" not in text, path
        assert "communitybig" not in text, path


def test_bigcommunity_profile_untouched() -> None:
    profile = json.loads(
        (PROFILES / "bigcommunity/profile.json").read_text(encoding="utf-8")
    )
    assert profile["id"] == "bigcommunity"
    assert (
        yaml.safe_load((COMMUNITY / "branding.desc").read_text(encoding="utf-8"))[
            "strings"
        ]["productName"]
        == "BigCommunity"
    )


def test_configuration_is_valid_yaml() -> None:
    files = sorted(PROFILE.glob("modules/*.conf")) + [PROFILE / "settings.conf"]
    for path in files:
        assert isinstance(yaml.safe_load(path.read_text(encoding="utf-8")), dict), path


def _luminance(hex_color: str) -> float:
    channels = []
    for i in (1, 3, 5):
        c = int(hex_color[i : i + 2], 16) / 255
        channels.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def _ratio(a: str, b: str) -> float:
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


# The window colors of the two QTStep themes the installer follows.
LIGHT_WINDOW, DARK_WINDOW = "#aaaaaa", "#3c3c3c"


def test_installer_icons_take_the_color_of_their_surface() -> None:
    # The step, avatar and section SVGs are white or mid-tone shapes; on the
    # light QTStep theme (white selection) they disappeared. IconImage tints
    # them on the CPU, which also works with QT_QUICK_BACKEND=software.
    sidebar = (BRANDING / "calamares-sidebar.qml").read_text(encoding="utf-8")
    assert "import QtQuick.Controls.impl" in sidebar
    assert sidebar.count("IconImage {") == 2
    assert "color: palette.highlightedText" in sidebar
    users = (BRANDING / "usersq.qml").read_text(encoding="utf-8")
    assert "color: root.palette.highlightedText" in users  # the avatar
    assert users.count("color: root.accentInk") == 3
    for page in ("summaryq.qml", "finishedq.qml"):
        assert "IconImage {" in (BRANDING / page).read_text(encoding="utf-8"), page


def _style_rule(selector: str) -> dict[str, str]:
    sheet = (BRANDING / "stylesheet.qss").read_text(encoding="utf-8")
    body = re.search(rf"^{re.escape(selector)} \{{(.*?)\}}", sheet, re.M | re.S)
    assert body, selector
    return dict(re.findall(r"([\w-]+): ([^;]+);", body.group(1)))


def test_passphrase_fields_are_whole() -> None:
    row = _style_rule("EncryptWidget")
    field = _style_rule("EncryptWidget QLineEdit")
    pixels = [
        int(re.match(r"\d+", field[key]).group())
        for key in ("min-height", "padding", "padding", "border", "border")
    ]
    assert row["min-height"] == row["max-height"] == f"{sum(pixels)}px"


def test_installer_secondary_text_and_inks_meet_aa() -> None:
    # palette.placeholderText is the text at half alpha (about 3.5:1 on the
    # QTStep themes): no label uses it any more.
    for page in BRANDING.glob("*.qml"):
        text = page.read_text(encoding="utf-8")
        assert "color: root.palette.placeholderText" not in text, page.name
        assert (
            "color: mandatory ? root.palette.windowText : root.palette.placeholderText"
            not in text
        )
    header = (BRANDING / "components/PageHeader.qml").read_text(encoding="utf-8")
    assert "descriptionColor: palette.placeholderText" not in header
    # Texts: 4.5:1 on their palette; line icons: 3:1.
    users = (BRANDING / "usersq.qml").read_text(encoding="utf-8")
    summary = (BRANDING / "summaryq.qml").read_text(encoding="utf-8")
    finished = (BRANDING / "finishedq.qml").read_text(encoding="utf-8")
    pairs = re.findall(
        r'(\w+Ink|accentColor): darkPalette \? "(#[0-9a-f]{6})" : "(#[0-9a-f]{6})"',
        users,
    )
    assert {name for name, _, _ in pairs} == {"accentInk", "goodInk", "badInk"}
    for name, dark, light in pairs:
        need = 3.0 if name == "accentInk" else 4.5
        assert _ratio(dark, DARK_WINDOW) >= need, name
        assert _ratio(light, LIGHT_WINDOW) >= need, name
    inks = re.findall(
        r'darkPalette \? "(#[0-9a-f]{6})" : "(#[0-9a-f]{6})"', summary + finished
    )
    assert len(inks) >= 6
    for dark, light in inks:
        assert (
            _ratio(dark, DARK_WINDOW) >= 3.0 and _ratio(light, LIGHT_WINDOW) >= 3.0
        ), (dark, light)


def test_installed_system_enables_big_wm_units() -> None:
    # enable_systemd do iso-profiles só vale na live; o sistema instalado
    # recebe só o que o módulo services lista.
    units = yaml.safe_load(
        (PROFILE / "modules/services.conf").read_text(encoding="utf-8")
    )["units"]
    enabled = {u["name"] for u in units if u["action"] == "enable"}
    assert {"big-wm-intel-gen4", "big-wm-grub-resolucao"} <= enabled


def test_installed_system_enables_only_units_of_this_edition() -> None:
    # Unidades de outras edições só geravam erros no log do Calamares
    # ("Unit sddm.service does not exist", lightdm contra o alias do wdm).
    units = yaml.safe_load(
        (PROFILE / "modules/services.conf").read_text(encoding="utf-8")
    )["units"]
    enabled = [u["name"] for u in units if u["action"] == "enable"]
    managers = [n for n in enabled if n in {"wdm", "sddm", "gdm", "lightdm"}]
    assert managers == ["wdm"]
    assert not {"pkgfile-update.timer", "cups-browsed"} & set(enabled)


def test_installed_system_does_not_enable_dnsmasq() -> None:
    # Com a configuração padrão o dnsmasq escutava em todas as interfaces e
    # respondia DNS a qualquer máquina da rede; o sistema resolve pelo
    # resolv.conf do NetworkManager e não o usa.
    units = yaml.safe_load(
        (PROFILE / "modules/services.conf").read_text(encoding="utf-8")
    )["units"]
    assert "dnsmasq" not in {u["name"] for u in units}
    enabled = {u["name"] for u in units if u["action"] == "enable"}
    assert {"ufw", "smb", "nmb"} <= enabled


def test_automatic_login_reaches_only_wdm() -> None:
    # O displaymanager do Calamares gravava a escolha na configuração do
    # LightDM, que esta edição não executa: marcar a opção não tinha efeito.
    settings = yaml.safe_load((PROFILE / "settings.conf").read_text(encoding="utf-8"))
    jobs = next(phase["exec"] for phase in settings["sequence"] if "exec" in phase)
    assert "displaymanager" not in jobs
    assert not (PROFILE / "modules/displaymanager.conf").exists()
    assert jobs.index("usersq") < jobs.index("wdm-autologin") < jobs.index("umount")
    users = yaml.safe_load(
        (PROFILE / "modules/usersq.conf").read_text(encoding="utf-8")
    )
    assert users["doAutologin"] is False


def test_pages_warn_about_physical_access() -> None:
    warning = "anyone with physical access to this computer can enter the account"
    users = (BRANDING / "usersq.qml").read_text(encoding="utf-8")
    summary = (BRANDING / "summaryq.qml").read_text(encoding="utf-8")
    assert "visible: config.doAutoLogin" in users
    assert warning in users and warning in summary
    assert 'Global.value("autoLoginUser")' in summary
