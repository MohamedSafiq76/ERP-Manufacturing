"""
Standard pagination classes for the ERP API.
"""
from rest_framework.pagination import PageNumberPagination


class StandardResultsPagination(PageNumberPagination):
    """Default pagination: 20 items per page, max 100."""
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


class LargeResultsPagination(PageNumberPagination):
    """Larger pagination for bulk exports: 50 items per page, max 500."""
    page_size = 50
    page_size_query_param = 'page_size'
    max_page_size = 500
