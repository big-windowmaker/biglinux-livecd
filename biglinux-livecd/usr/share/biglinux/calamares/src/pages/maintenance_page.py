# src/pages/maintenance_page.py

"""
Maintenance Page for BigLinux Calamares Configuration Tool
System maintenance and restore tools page
"""

import logging

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import GObject, Gtk

from ..infrastructure.accessibility import announce
from ..infrastructure.i18n import _
from ..infrastructure.widgets import create_card_row, create_option_card
from ..services import InstallService, SystemService


class MaintenancePage(Gtk.Box):
    """Page with system maintenance and restore options"""

    __gsignals__ = {"navigate": (GObject.SignalFlags.RUN_FIRST, None, (str, object))}

    def __init__(self, system_service: SystemService, install_service: InstallService):
        super().__init__(
            orientation=Gtk.Orientation.VERTICAL,
            halign=Gtk.Align.FILL,
            valign=Gtk.Align.FILL,
            hexpand=True,
            vexpand=True,
        )

        self.logger = logging.getLogger(__name__)
        self.install_service = install_service
        self.system_service = system_service

        self.add_css_class("maintenance-page")

        self.create_content()
        self.logger.debug("MaintenancePage initialized")

    def create_content(self):
        """Create the maintenance page content."""
        snapshot_card = create_option_card(
            icon_name="document-save-as",
            title=_("Snapshot and backups"),
            description=_("Restore restore points of the installed system."),
            button_text=_("Start"),
            button_style="secondary",
            callback=self.on_snapshot_clicked,
        )

        restore_card = create_option_card(
            icon_name="document-revert",
            title=_("Restore system settings"),
            description=_(
                "Utility that facilitates the restoration of the installed system, especially the restoration of the system boot (Grub).\n\nIt can also be used to access the package manager and terminal of the installed system."
            ),
            button_text=_("Start"),
            button_style="suggested-action",
            callback=self.on_restore_clicked,
        )
        cards = [snapshot_card, restore_card]

        if self.system_service.can_manage_efi_entries():
            efi_card = create_option_card(
                icon_name="drive-harddisk-system",
                title=_("EFI Entry Manager"),
                description=_(
                    "Advanced tool to add, remove, or change boot entries in the UEFI firmware."
                ),
                button_text=_("Start"),
                button_style="secondary",
                callback=self.on_efi_manager_clicked,
            )
            cards.append(efi_card)

        self.append(create_card_row(cards))

    def on_restore_clicked(self, button):
        self.logger.info("System restore tool requested")
        self.install_service.start_maintenance_tool("grub_restore")

    def on_snapshot_clicked(self, button):
        self.logger.info("Snapshot backup tool requested")
        self.install_service.start_maintenance_tool("timeshift")

    def on_efi_manager_clicked(self, button):
        self.logger.info("EFI Entry Manager requested")
        self.install_service.start_maintenance_tool("efi_manager")

    def on_page_activated(self):
        self.logger.debug("MaintenancePage activated")
        announce(
            self, _("System Maintenance: choose Snapshot, Restore, or EFI Manager")
        )

    def cleanup(self):
        self.logger.debug("MaintenancePage cleanup")


GObject.type_register(MaintenancePage)
