from datetime import datetime, timezone

from core.job import FAILED, SCHEDULED, Job


def weekly(service_time, **kw):
    return Job(service_time=service_time, timezone="America/Denver",
               lead_minutes=0, repeat_weekly=True, **kw)


def test_moves_to_next_week_after_a_failed_run():
    job = weekly("2026-12-20T10:45", status=FAILED)
    job.reschedule_weekly(datetime(2026, 12, 20, 18, 15, tzinfo=timezone.utc))
    assert (job.service_time, job.status) == ("2026-12-27T10:45", SCHEDULED)


def test_skips_every_missed_week():
    job = weekly("2026-12-20T10:45")
    job.reschedule_weekly(datetime(2027, 1, 12, tzinfo=timezone.utc))
    assert job.service_time == "2027-01-17T10:45"


def test_midweek_start_now_keeps_sunday():
    job = weekly("2026-12-20T10:45")
    job.reschedule_weekly(datetime(2026, 12, 17, tzinfo=timezone.utc))
    assert job.service_time == "2026-12-20T10:45"


def test_stays_at_local_time_across_daylight_saving():
    job = weekly("2027-03-07T10:45")
    assert job.connect_at().astimezone(timezone.utc).hour == 17
    job.reschedule_weekly(datetime(2027, 3, 8, tzinfo=timezone.utc))
    assert job.service_time == "2027-03-14T10:45"
    assert job.connect_at().astimezone(timezone.utc).hour == 16
