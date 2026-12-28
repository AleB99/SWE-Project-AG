"""Model AG's participant traffic through its public gateway."""

import random
from time import monotonic
from uuid import uuid4

from gevent import sleep
from locust import HttpUser, constant_pacing, events, task
from locust.exception import StopUser


@events.init_command_line_parser.add_listener
def options(parser):
    parser.add_argument("--event-code", env_var="LOCUST_EVENT_CODE", is_required=True)
    parser.add_argument("--workload", choices=["read-only", "mixed"], default="read-only")


class Participant(HttpUser):
    wait_time = constant_pacing(1)

    def on_start(self):
        opts = self.environment.parsed_options
        code = opts.event_code.strip().upper()
        self.mixed = opts.workload == "mixed"
        self.client.get(f"/join/{code}", name="/join/[code]")
        joined = self.client.get(f"/api/join/{code}", name="/api/join/[code]")
        if joined.status_code != 200:
            raise StopUser("Use a valid dedicated event code")
        self.event = f"/api/sessions/{joined.json()['id']}"
        self.questions = f"{self.event}/questions"
        sleep(random.uniform(0, 2))
        self.next_questions = self.next_event = monotonic()

    @task
    def participate(self):
        now = monotonic()
        if now >= self.next_event:
            self.client.get(self.event, name="event metadata")
            self.next_event = max(now, self.next_event + 5)
        if now < self.next_questions:
            return
        self.next_questions = max(now, self.next_questions + 2)
        with self.client.get(self.questions, name="list questions", catch_response=True) as response:
            if response.status_code != 200:
                return
            try:
                questions = response.json()
                if not isinstance(questions, list) or any(
                    type(q["id"]) is not int or type(q["has_voted"]) is not bool for q in questions
                ):
                    raise ValueError
            except (KeyError, TypeError, ValueError):
                response.failure("Invalid question list")
                return
        if not self.mixed:
            return
        if random.random() < 0.02:
            self.client.post(self.questions, json={"text": f"Load test {uuid4().hex}"}, name="ask")
        if questions and random.random() < 0.10:
            q = random.choice(questions)
            method = "DELETE" if q["has_voted"] else "POST"
            self.client.request(method, f"{self.questions}/{q['id']}/vote", name=f"{method} vote")


class Presenter(HttpUser):
    """One presenter creates and manages a separate event during each run."""

    fixed_count = 1
    wait_time = constant_pacing(5)

    def on_start(self):
        with self.client.post(
            "/api/sessions", params={"title": "Locust presenter event"},
            name="presenter create event", catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure("Could not create presenter event")
                raise StopUser()
            self.event = f"/api/sessions/{response.json()['id']}"

    @task
    def manage(self):
        self.client.get(self.event, name="presenter event")
        self.client.get(
            f"{self.event}/questions", params={"presenter": "true"}, name="presenter questions"
        )
