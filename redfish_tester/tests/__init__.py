"""匯入所有測試模組以觸發 @testcase 註冊."""

from . import (  # noqa: F401
    proto,
    auth,
    systems,
    chassis,
    managers,
    update_service,
    account_service,
    services_misc,
    validation_crawl,
    errors,
    write_actions,
)
