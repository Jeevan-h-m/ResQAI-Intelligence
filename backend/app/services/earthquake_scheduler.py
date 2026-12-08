
import logging

from apscheduler.schedulers.background import BackgroundScheduler

from backend.app.services.earthquake_service import (
    sync_earthquakes_to_database,
)

logger = logging.getLogger(__name__)

scheduler = BackgroundScheduler(timezone="UTC")


def scheduled_earthquake_sync():
    """Synchronize USGS earthquake data in the background."""
    print("RESQAI: Automatic USGS sync started!")
    try:
        result = sync_earthquakes_to_database()
        print("RESQAI: Automatic USGS sync completed!", result)
        logger.info(
            "Scheduled earthquake sync completed: %s",
            result,
        )

    except Exception:
        logger.exception("Scheduled earthquake sync failed")



def start_earthquake_scheduler():
    """Sync immediately, then synchronize every five minutes."""

    if scheduler.running:
        return

    print("RESQAI: Initial earthquake sync started!")

    # Fetch the latest seven days and save them to MySQL.
    scheduled_earthquake_sync()

    # Start recurring synchronization.
    scheduler.add_job(
        scheduled_earthquake_sync,
        trigger="interval",
        minutes=1,
        id="earthquake_sync",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    scheduler.start()

    logger.info("Earthquake scheduler started (every one minute)")
    print("RESQAI: Earthquake scheduler started!")
    print("RESQAI: Next automatic sync in 1 minute.")
    
    



def stop_earthquake_scheduler():
    """Stop the background scheduler."""

    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("Earthquake scheduler stopped")
