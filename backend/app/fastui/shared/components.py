"""
Shared UI components for FastUI application.

This module provides reusable UI components that are used across
different parts of the application.
"""

from typing import List, Dict, Any, Optional, Union, Callable
from datetime import datetime
from fastui import AnyComponent
from fastui.components import (
    Page, Heading, Paragraph, Div, Card, Grid, Table, Button, Link,
    Form, Input, Select, Textarea, Checkbox, Modal, Toast, Badge,
    Chart, Progress, Spinner, Tabs, Tab, Details, Summary
)
from fastui.events import GoToEvent, BackEvent, PageEvent
from .models import (
    UINotification, NotificationType, TableConfig, FormConfig, 
    StatsCard, ErrorInfo, BreadcrumbItem, NavigationItem,
    ChartConfig, ModalConfig, ThemeConfig
)
from ..config import ui_settings


class SharedComponents:
    """Factory class for shared UI components."""
    
    @staticmethod
    def create_notification_toast(notification: UINotification) -> AnyComponent:
        """Create notification toast component."""
        type_styles = {
            NotificationType.INFO: "bg-blue-50 border-blue-200 text-blue-800",
            NotificationType.SUCCESS: "bg-green-50 border-green-200 text-green-800",
            NotificationType.WARNING: "bg-yellow-50 border-yellow-200 text-yellow-800",
            NotificationType.ERROR: "bg-red-50 border-red-200 text-red-800"
        }
        
        type_icons = {
            NotificationType.INFO: "ℹ️",
            NotificationType.SUCCESS: "✅",
            NotificationType.WARNING: "⚠️",
            NotificationType.ERROR: "❌"
        }
        
        return Toast(
            title=notification.title,
            body=notification.message,
            position=notification.position.value,
            auto_hide=not notification.persistent,
            delay=notification.duration_ms,
            class_name=type_styles.get(notification.type, type_styles[NotificationType.INFO])
        )
    
    @staticmethod
    def create_data_table(
        data: List[Dict[str, Any]],
        config: TableConfig,
        page: int = 1,
        total_pages: int = 1,
        total_records: int = 0
    ) -> List[AnyComponent]:
        """Create data table with pagination and search."""
        components = []
        
        # Search bar (if enabled)
        if config.searchable:
            components.append(
                Div(
                    class_name="mb-4",
                    components=[
                        Input(
                            name="search",
                            placeholder="Search...",
                            type="search",
                            class_name="max-w-md"
                        )
                    ]
                )
            )
        
        # Table
        table_columns = [col.title for col in config.columns]
        components.append(
            Card(
                components=[
                    Table(
                        data=data,
                        columns=table_columns,
                        class_name=" ".join([
                            "table",
                            "table-striped" if config.striped else "",
                            "table-hover" if config.hover else "",
                            "table-sm" if config.compact else "",
                        ]).strip()
                    )
                ]
            )
        )
        
        # Pagination (if enabled)
        if config.paginated and total_pages > 1:
            components.append(
                SharedComponents._create_pagination(page, total_pages, total_records)
            )
        
        return components
    
    @staticmethod
    def create_dynamic_form(config: FormConfig, initial_data: Optional[Dict[str, Any]] = None) -> AnyComponent:
        """Create dynamic form based on configuration."""
        form_fields = []
        
        for field in config.fields:
            # Create form field based on type
            if field.type == "text":
                form_fields.append(
                    Input(
                        name=field.name,
                        title=field.label,
                        required=field.required,
                        placeholder=field.placeholder,
                        help_text=field.help_text,
                        initial=initial_data.get(field.name) if initial_data else field.default_value,
                        min_length=field.min_length,
                        max_length=field.max_length,
                        pattern=field.pattern,
                        disabled=field.disabled,
                        readonly=field.readonly
                    )
                )
            elif field.type == "email":
                form_fields.append(
                    Input(
                        name=field.name,
                        title=field.label,
                        input_type="email",
                        required=field.required,
                        placeholder=field.placeholder,
                        help_text=field.help_text,
                        initial=initial_data.get(field.name) if initial_data else field.default_value,
                        disabled=field.disabled,
                        readonly=field.readonly
                    )
                )
            elif field.type == "password":
                form_fields.append(
                    Input(
                        name=field.name,
                        title=field.label,
                        input_type="password",
                        required=field.required,
                        placeholder=field.placeholder,
                        help_text=field.help_text,
                        min_length=field.min_length,
                        max_length=field.max_length,
                        disabled=field.disabled,
                        readonly=field.readonly
                    )
                )
            elif field.type == "number":
                form_fields.append(
                    Input(
                        name=field.name,
                        title=field.label,
                        input_type="number",
                        required=field.required,
                        placeholder=field.placeholder,
                        help_text=field.help_text,
                        initial=initial_data.get(field.name) if initial_data else field.default_value,
                        disabled=field.disabled,
                        readonly=field.readonly
                    )
                )
            elif field.type == "textarea":
                form_fields.append(
                    Textarea(
                        name=field.name,
                        title=field.label,
                        required=field.required,
                        placeholder=field.placeholder,
                        help_text=field.help_text,
                        initial=initial_data.get(field.name) if initial_data else field.default_value,
                        disabled=field.disabled,
                        readonly=field.readonly,
                        rows=5
                    )
                )
            elif field.type == "select":
                form_fields.append(
                    Select(
                        name=field.name,
                        title=field.label,
                        options=field.options or [],
                        required=field.required,
                        help_text=field.help_text,
                        initial=initial_data.get(field.name) if initial_data else field.default_value,
                        multiple=field.multiple,
                        disabled=field.disabled
                    )
                )
            elif field.type == "checkbox":
                form_fields.append(
                    Checkbox(
                        name=field.name,
                        title=field.label,
                        help_text=field.help_text,
                        initial=initial_data.get(field.name) if initial_data else field.default_value,
                        disabled=field.disabled
                    )
                )
        
        return Form(
            form_fields=form_fields,
            submit_url=config.submit_url,
            method=config.method,
            loading=True,
            submit_trigger=PageEvent(name="form-submit")
        )
    
    @staticmethod
    def create_stats_cards(cards: List[StatsCard]) -> AnyComponent:
        """Create statistics cards grid."""
        card_components = []
        
        for card in cards:
            # Determine trend styling
            trend_styles = {
                "up": "text-green-600",
                "down": "text-red-600",
                "neutral": "text-gray-600"
            }
            
            trend_icons = {
                "up": "↗️",
                "down": "↘️",
                "neutral": "➡️"
            }
            
            card_content = [
                Div(
                    class_name="flex items-center justify-between mb-2",
                    components=[
                        Heading(card.title, level=4, class_name="text-sm font-medium text-gray-500"),
                        Paragraph(card.icon or "", class_name="text-xl") if card.icon else Div()
                    ]
                ),
                Paragraph(
                    str(card.value),
                    class_name="text-3xl font-bold text-gray-900 mb-1"
                )
            ]
            
            if card.subtitle:
                card_content.append(
                    Paragraph(card.subtitle, class_name="text-sm text-gray-600")
                )
            
            if card.change is not None:
                change_color = trend_styles.get(card.trend, "text-gray-600")
                change_icon = trend_icons.get(card.trend, "")
                card_content.append(
                    Div(
                        class_name="flex items-center mt-2",
                        components=[
                            Paragraph(change_icon, class_name="mr-1"),
                            Paragraph(
                                f"{card.change:+.1f}%",
                                class_name=f"text-sm {change_color}"
                            ),
                            Paragraph(
                                card.change_label or "",
                                class_name="text-sm text-gray-500 ml-2"
                            ) if card.change_label else Div()
                        ]
                    )
                )
            
            if card.action_url and card.action_text:
                card_content.append(
                    Button(
                        card.action_text,
                        on_click=GoToEvent(url=card.action_url),
                        class_name="mt-4 btn-sm btn-primary"
                    )
                )
            
            card_components.append(
                Card(
                    class_name="p-6",
                    components=card_content
                )
            )
        
        return Grid(
            columns=min(len(cards), 4),
            gap=6,
            components=card_components
        )
    
    @staticmethod
    def create_error_page(error: ErrorInfo) -> List[AnyComponent]:
        """Create error page component."""
        return [
            Div(
                class_name="min-h-screen flex items-center justify-center bg-gray-50",
                components=[
                    Card(
                        class_name="max-w-md w-full text-center p-8",
                        components=[
                            Paragraph("❌", class_name="text-6xl mb-4"),
                            Heading(f"Error {error.code}", level=1, class_name="text-2xl font-bold text-gray-900 mb-4"),
                            Paragraph(
                                error.user_message or error.message,
                                class_name="text-gray-600 mb-6"
                            ),
                            
                            # Action buttons
                            Div(
                                class_name="space-y-3",
                                components=[
                                    Button(
                                        "Try Again",
                                        on_click=PageEvent(name="retry"),
                                        class_name="w-full btn-primary"
                                    ) if error.retry_available else Div(),
                                    Button(
                                        "Go Home",
                                        on_click=GoToEvent(url="/dashboard"),
                                        class_name="w-full btn-outline"
                                    ),
                                    Button(
                                        "Contact Support",
                                        on_click=GoToEvent(url=f"mailto:{error.support_contact}"),
                                        class_name="w-full btn-link"
                                    ) if error.support_contact else Div()
                                ]
                            ),
                            
                            # Technical details (if enabled)
                            Details(
                                summary=Summary("Technical Details"),
                                open=False,
                                components=[
                                    Div(
                                        class_name="mt-4 p-4 bg-gray-100 rounded text-left",
                                        components=[
                                            Paragraph(f"Error Code: {error.code}", class_name="text-sm font-mono"),
                                            Paragraph(f"Message: {error.message}", class_name="text-sm font-mono"),
                                            Paragraph(f"Timestamp: {error.timestamp.isoformat()}", class_name="text-sm font-mono"),
                                            Paragraph(
                                                f"Details: {error.details}",
                                                class_name="text-sm font-mono"
                                            ) if error.details else Div()
                                        ]
                                    )
                                ]
                            ) if error.show_details else Div()
                        ]
                    )
                ]
            )
        ]
    
    @staticmethod
    def create_breadcrumbs(items: List[BreadcrumbItem]) -> AnyComponent:
        """Create breadcrumb navigation."""
        breadcrumb_items = []
        
        for i, item in enumerate(items):
            # Add separator (except for first item)
            if i > 0:
                breadcrumb_items.append(
                    Paragraph("/", class_name="mx-2 text-gray-400")
                )
            
            # Add breadcrumb item
            if item.active or not item.url:
                breadcrumb_items.append(
                    Paragraph(
                        item.label,
                        class_name=f"{'font-medium text-gray-900' if item.active else 'text-gray-500'}"
                    )
                )
            else:
                breadcrumb_items.append(
                    Link(
                        components=[Paragraph(item.label)],
                        on_click=GoToEvent(url=item.url),
                        class_name="text-blue-600 hover:text-blue-800"
                    )
                )
        
        return Div(
            class_name="flex items-center text-sm py-2",
            components=breadcrumb_items
        )
    
    @staticmethod
    def create_sidebar_navigation(items: List[NavigationItem], active_key: str = "") -> AnyComponent:
        """Create sidebar navigation menu."""
        nav_components = []
        
        for item in items:
            # Skip disabled items
            if item.disabled:
                continue
            
            is_active = active_key == item.url or (item.children and any(
                child.url == active_key for child in item.children
            ))
            
            # Main navigation item
            item_components = [
                Link(
                    components=[
                        Div(
                            class_name=f"flex items-center space-x-3 px-3 py-2 text-sm rounded-md {'bg-blue-100 text-blue-700' if is_active else 'text-gray-700 hover:bg-gray-100'}",
                            components=[
                                Paragraph(item.icon or "", class_name="text-lg") if item.icon else Div(),
                                Paragraph(item.label),
                                Badge(item.badge, class_name="ml-auto bg-red-100 text-red-800") if item.badge else Div()
                            ]
                        )
                    ],
                    on_click=GoToEvent(url=item.url) if item.url else PageEvent(name="toggle-submenu", data={"item": item.label})
                )
            ]
            
            # Submenu items
            if item.children and is_active:
                submenu_items = []
                for child in item.children:
                    if child.disabled:
                        continue
                    
                    child_active = active_key == child.url
                    submenu_items.append(
                        Link(
                            components=[
                                Div(
                                    class_name=f"flex items-center space-x-3 px-6 py-1 text-sm {'text-blue-700 font-medium' if child_active else 'text-gray-600 hover:text-gray-900'}",
                                    components=[
                                        Paragraph(child.icon or "•", class_name="text-sm"),
                                        Paragraph(child.label),
                                        Badge(child.badge, class_name="ml-auto bg-red-100 text-red-800") if child.badge else Div()
                                    ]
                                )
                            ],
                            on_click=GoToEvent(url=child.url) if child.url else PageEvent(name="menu-action")
                        )
                    )
                
                if submenu_items:
                    item_components.append(
                        Div(
                            class_name="ml-3 border-l border-gray-200 pl-3 space-y-1",
                            components=submenu_items
                        )
                    )
            
            nav_components.append(
                Div(
                    class_name="space-y-1",
                    components=item_components
                )
            )
        
        return Div(
            class_name="space-y-2",
            components=nav_components
        )
    
    @staticmethod
    def create_loading_spinner(message: str = "Loading...") -> AnyComponent:
        """Create loading spinner component."""
        return Div(
            class_name="flex items-center justify-center py-8",
            components=[
                Div(
                    class_name="text-center",
                    components=[
                        Spinner(),
                        Paragraph(message, class_name="mt-2 text-gray-600")
                    ]
                )
            ]
        )
    
    @staticmethod
    def create_empty_state(
        title: str,
        description: str,
        action_text: Optional[str] = None,
        action_url: Optional[str] = None,
        icon: str = "📭"
    ) -> AnyComponent:
        """Create empty state component."""
        components = [
            Paragraph(icon, class_name="text-6xl mb-4"),
            Heading(title, level=2, class_name="text-xl font-semibold text-gray-900 mb-2"),
            Paragraph(description, class_name="text-gray-600 mb-6")
        ]
        
        if action_text and action_url:
            components.append(
                Button(
                    action_text,
                    on_click=GoToEvent(url=action_url),
                    class_name="btn-primary"
                )
            )
        
        return Div(
            class_name="text-center py-12",
            components=components
        )
    
    @staticmethod
    def create_confirmation_modal(
        title: str,
        message: str,
        confirm_text: str = "Confirm",
        cancel_text: str = "Cancel",
        confirm_variant: str = "primary",
        on_confirm: Optional[str] = None
    ) -> AnyComponent:
        """Create confirmation modal component."""
        return Modal(
            title=title,
            body=[
                Paragraph(message, class_name="text-gray-600")
            ],
            footer=[
                Button(
                    cancel_text,
                    on_click=PageEvent(name="modal-close"),
                    class_name="btn-outline mr-3"
                ),
                Button(
                    confirm_text,
                    on_click=PageEvent(name="modal-confirm", data={"action": on_confirm}),
                    class_name=f"btn-{confirm_variant}"
                )
            ]
        )
    
    @staticmethod
    def _create_pagination(page: int, total_pages: int, total_records: int) -> AnyComponent:
        """Create pagination component."""
        pagination_items = []
        
        # Previous button
        if page > 1:
            pagination_items.append(
                Button(
                    "Previous",
                    on_click=PageEvent(name="paginate", data={"page": page - 1}),
                    class_name="btn-sm btn-outline"
                )
            )
        
        # Page numbers (show up to 5 pages around current)
        start_page = max(1, page - 2)
        end_page = min(total_pages, page + 2)
        
        if start_page > 1:
            pagination_items.append(
                Button(
                    "1",
                    on_click=PageEvent(name="paginate", data={"page": 1}),
                    class_name="btn-sm btn-outline"
                )
            )
            if start_page > 2:
                pagination_items.append(
                    Paragraph("...", class_name="px-2 text-gray-500")
                )
        
        for p in range(start_page, end_page + 1):
            pagination_items.append(
                Button(
                    str(p),
                    on_click=PageEvent(name="paginate", data={"page": p}),
                    class_name=f"btn-sm {'btn-primary' if p == page else 'btn-outline'}"
                )
            )
        
        if end_page < total_pages:
            if end_page < total_pages - 1:
                pagination_items.append(
                    Paragraph("...", class_name="px-2 text-gray-500")
                )
            pagination_items.append(
                Button(
                    str(total_pages),
                    on_click=PageEvent(name="paginate", data={"page": total_pages}),
                    class_name="btn-sm btn-outline"
                )
            )
        
        # Next button
        if page < total_pages:
            pagination_items.append(
                Button(
                    "Next",
                    on_click=PageEvent(name="paginate", data={"page": page + 1}),
                    class_name="btn-sm btn-outline"
                )
            )
        
        return Div(
            class_name="flex items-center justify-between mt-6",
            components=[
                Paragraph(
                    f"Showing {(page - 1) * 20 + 1}-{min(page * 20, total_records)} of {total_records} results",
                    class_name="text-sm text-gray-700"
                ),
                Div(
                    class_name="flex space-x-2",
                    components=pagination_items
                )
            ]
        )