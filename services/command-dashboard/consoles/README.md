# Portal consoles

One module per console. The dashboard imports every module in this package at startup.

```python
# consoles/my_desk.py
NAV = [("Operations", "My Desk", "/my-desk")]  # (sidebar section, label, path)

def register(app, page):
    @app.route("/my-desk")
    def my_desk():
        return page("My Desk", "/my-desk", "<div>...</div>")
```

- An existing sidebar section gets the entry appended. A new section name is added before "System".
- Protect routes and APIs with `korenet_auth.require_role(...)` or the session check used by `workflow_fabric.py`.
- Show real backend data, or an explicit `activation_required` state. Never show synthetic data.
- Put tests in `test_consoles_<module>.py`.
