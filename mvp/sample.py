"""Explore the fictional museum without making external requests."""
from audit_ui import show_audit


def render():
    show_audit(None, sample=True)


if __name__ == "__main__":
    render()
