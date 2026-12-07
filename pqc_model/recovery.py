"""Compatibility imports for the peripheral recovery consent experiment.

The implementation lives in contrib.recovery.consent. Existing controller and
test imports retain the same class identities and one-use consent behavior.
"""

from contrib.recovery.consent import TTL_NS, CLIApprovalProvider, RecoveryManager

__all__ = ["CLIApprovalProvider", "RecoveryManager", "TTL_NS"]
