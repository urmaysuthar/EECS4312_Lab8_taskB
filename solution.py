## Student Name: Urmay Suthar
## Student ID: 218491555

"""
Task B: Event Registration with Waitlist
Implementation for EECS 4312 Lab 8 - Vibe Coding
Updated for Lab 9 with persona-based constraints.

ASSUMPTIONS MADE:
1. User IDs are case-sensitive strings (e.g., "John" != "john").
2. Canceling a user that does not exist in the system raises NotFound exception.
3. The system runs in a single-threaded environment - operations are processed sequentially.
4. After each register/cancel operation, the caller can call snapshot() to obtain the updated registered and waitlist lists (satisfies the "output" requirement).
5. No persistence - everything is stored in memory only.
6. The class instance manages a single event only.
7. The cancel method now returns a string explanation when a promotion occurs (for Mo's need for transparency).
"""

from dataclasses import dataclass
from typing import List, Optional


class DuplicateRequest(Exception):
    """Raised if a user tries to register but is already registered or waitlisted."""
    pass


class NotFound(Exception):
    """Raised if a user cannot be found for cancellation (if required by handout)."""
    pass


@dataclass(frozen=True)
class UserStatus:
    """
    state:
      - "registered"
      - "waitlisted"
      - "none"
    position: 1-based waitlist position if waitlisted; otherwise None
    """
    state: str
    position: Optional[int] = None


class EventRegistration:
    """
    Manages event registration with a fixed capacity and a FIFO waitlist.
    User IDs are case‑sensitive strings.
    Canceling a non‑existent user raises NotFound.
    Operations are processed sequentially (no concurrency).
    After each register/cancel, the caller may call snapshot() to obtain the
    updated registered and waitlist lists.
    The cancel method now returns an optional explanation string when a promotion occurs.
    """

    def __init__(self, capacity: int) -> None:
        """
        Args:
            capacity: maximum number of registered users (>= 0)
        """
        self.capacity = capacity
        self.registered: List[str] = []      # order of registration
        self.waitlist: List[str] = []        # FIFO order

    def register(self, user_id: str) -> UserStatus:
        """
        Register a user:
          - if capacity available -> registered
          - else -> waitlisted (FIFO)

        Raises:
            DuplicateRequest if user already exists (registered or waitlisted)

        Returns:
            UserStatus indicating the new state of the user.
        """
        if user_id in self.registered or user_id in self.waitlist:
            raise DuplicateRequest(f"User '{user_id}' already in system")

        if len(self.registered) < self.capacity:
            self.registered.append(user_id)
            return UserStatus(state="registered")
        else:
            self.waitlist.append(user_id)
            position = len(self.waitlist)
            return UserStatus(state="waitlisted", position=position)

    def cancel(self, user_id: str) -> Optional[str]:
        """
        Cancel a user:
          - if registered -> remove and promote earliest waitlisted user (if any)
          - if waitlisted -> remove from waitlist
          - if user not found, raise NotFound

        Returns:
            A string explanation if a promotion occurred (e.g., "bob was promoted because alice cancelled"),
            otherwise None. This satisfies Mo's need for transparency.
        """
        if user_id in self.registered:
            self.registered.remove(user_id)
            if self.waitlist:
                promoted = self.waitlist.pop(0)   # FIFO
                self.registered.append(promoted)
                return f"{promoted} was promoted because {user_id} cancelled"
            return None  # no promotion, just removal
        elif user_id in self.waitlist:
            self.waitlist.remove(user_id)
            return None  # no promotion, just removal from waitlist
        else:
            raise NotFound(f"User '{user_id}' not found in system")

    def status(self, user_id: str) -> UserStatus:
        """
        Return status of a user:
          - registered
          - waitlisted with position (1-based)
          - none
        """
        if user_id in self.registered:
            return UserStatus(state="registered")
        elif user_id in self.waitlist:
            position = self.waitlist.index(user_id) + 1
            return UserStatus(state="waitlisted", position=position)
        else:
            return UserStatus(state="none")

    def snapshot(self) -> dict:
        """
        Return a deterministic snapshot of internal state.
        Useful for testing and meeting the "output" requirement.
        """
        return {
            "registered": self.registered.copy(),
            "waitlist": self.waitlist.copy()
        }