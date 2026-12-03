# Design Explanation

## How do you connect an event change, its intended recipients, Redis work, and delivery records?

Event changes, recipients, redis work, and delivery records are all tied through the use of event_id which holds the specific event that the user is going to, the username as it is unique, and even the redis messages id. 

## What prevents duplicate successful delivery records?

My system checks against itself with checking the database and even checks a stream to insure that no duplicate records are sent twice

## What happens if the venue update is saved but publishing notification work fails? Explain your implemented recovery path and any remaining limitation.

If the notifications were to fail, they would be marked down in the system as pending and eventually will be ran again. When the worker starts again it wil read the pending rows and send the notifications as well if the stream is idle. The limitations currently is that the redis and database do not share transactions. If a notification fails and is still pending, it can be a while until it gets sent as the worker would need to either restart or if the stream stays busy it could be pushed back. 

## When is a notification task acknowledged, and what happens if processing stops before acknowledgment?

A notification is acknowledged with a cursor write and database write and not when the Redis acknowledges it. If the processor stops before acknowledged in the case of the worker, it will be kept as pending until it is eventually sent.

## How do you distinguish an older venue-change notification from the latest one?

Through the change id. These are given by the venue_change table which holds the dates and a new change_id with each change.

## Why does a successful simulated delivery record not establish exactly-once delivery through a real external email or text provider?

Because these would be separate processes and because of that, they could create more issues with sending notifications. My worker could fail while a message could be sending and the database could still be marked as pending, ultimately sending twice. My system was built to handle the errors but I cannot say that a provider would implement the same.