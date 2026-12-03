"""Load test for a running instance (not collected by pytest).

    pip install locust
    locust -f tests/s14_resilience/locustfile.py --host http://localhost:8000 \\
           --users 20 --spawn-rate 5 --run-time 2m --headless

Point it at a local or staging instance seeded with the demo accounts and
at least one locked study. It only reads, and signs in with the demo
password from DEMO_PASSWORD (default demo1234). Never run it against a
deployment that holds anything but synthetic data.
"""

import os
import random

try:
    from locust import HttpUser, between, task
except ImportError:      # the file can be imported without locust installed
    HttpUser = object

    def between(*_args):
        return None

    def task(weight=1):
        def wrap(fn):
            return fn
        return wrap(weight) if callable(weight) else wrap

PASSWORD = os.getenv("DEMO_PASSWORD", "demo1234")


class _SignedIn(HttpUser):
    abstract = True
    wait_time = between(1, 4)
    email = ""

    def on_start(self):
        r = self.client.post("/api/auth/login", json={"email": self.email, "password": PASSWORD})
        r.raise_for_status()
        studies = self.client.get("/api/protocols").json()
        self.study = studies[0]["id"] if studies else None

    def study_get(self, path: str, name: str):
        if self.study is not None:
            self.client.get(path.format(pid=self.study), name=name)


class DataManager(_SignedIn):
    """Reviews data and queries all day."""
    weight = 3
    email = "dm@phoenix.demo"

    @task(5)
    def data_review(self):
        self.study_get("/api/protocols/{pid}/data", "data review")

    @task(3)
    def queries(self):
        self.client.get("/api/queries", name="queries")

    @task(2)
    def dashboard(self):
        self.study_get("/api/dashboard/{pid}", "dashboard")

    @task(1)
    def page_status(self):
        self.study_get("/api/dashboard/{pid}/page-status", "page status")


class SiteCoordinator(_SignedIn):
    """Opens patients and their visits."""
    weight = 5
    email = "crc@bgh.demo"

    @task(4)
    def my_values(self):
        visit = random.choice(["Screening", "Day 1", "Week 4", "Week 12"])
        if self.study is not None:
            self.client.get(f"/api/protocols/{self.study}/data", params={"visit": visit}, name="site values by visit")

    @task(2)
    def my_queries(self):
        self.client.get("/api/queries", params={"status": "open"}, name="site open queries")

    @task(1)
    def notifications(self):
        self.client.get("/api/notifications/unread-count", name="unread count")


class Monitor(_SignedIn):
    weight = 1
    email = "cra@phoenix.demo"

    @task
    def page_status(self):
        self.study_get("/api/dashboard/{pid}/page-status", "page status")
