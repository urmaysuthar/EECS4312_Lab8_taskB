import pytest

from solution import EventRegistration, UserStatus, DuplicateRequest, NotFound


def test_register_until_capacity_then_waitlist_fifo_positions():
    er = EventRegistration(capacity=2)

    s1 = er.register("u1")
    s2 = er.register("u2")
    s3 = er.register("u3")
    s4 = er.register("u4")

    assert s1 == UserStatus("registered")
    assert s2 == UserStatus("registered")
    assert s3 == UserStatus("waitlisted", 1)
    assert s4 == UserStatus("waitlisted", 2)

    snap = er.snapshot()
    assert snap["registered"] == ["u1", "u2"]
    assert snap["waitlist"] == ["u3", "u4"]


def test_cancel_registered_promotes_earliest_waitlisted_fifo():
    er = EventRegistration(capacity=1)
    er.register("u1")
    er.register("u2")  # waitlist
    er.register("u3")  # waitlist

    er.cancel("u1")  # should promote u2

    assert er.status("u1") == UserStatus("none")
    assert er.status("u2") == UserStatus("registered")
    assert er.status("u3") == UserStatus("waitlisted", 1)

    snap = er.snapshot()
    assert snap["registered"] == ["u2"]
    assert snap["waitlist"] == ["u3"]


def test_duplicate_register_raises_for_registered_and_waitlisted():
    er = EventRegistration(capacity=1)
    er.register("u1")
    with pytest.raises(DuplicateRequest):
        er.register("u1")

    er.register("u2")  # waitlisted
    with pytest.raises(DuplicateRequest):
        er.register("u2")


def test_waitlisted_cancel_removes_and_updates_positions():
    er = EventRegistration(capacity=1)
    er.register("u1")
    er.register("u2")  # waitlist pos1
    er.register("u3")  # waitlist pos2

    er.cancel("u2")    # remove from waitlist

    assert er.status("u2") == UserStatus("none")
    assert er.status("u3") == UserStatus("waitlisted", 1)

    snap = er.snapshot()
    assert snap["registered"] == ["u1"]
    assert snap["waitlist"] == ["u3"]


def test_capacity_zero_all_waitlisted_and_promotion_never_happens():
    er = EventRegistration(capacity=0)
    assert er.register("u1") == UserStatus("waitlisted", 1)
    assert er.register("u2") == UserStatus("waitlisted", 2)

    # No one can ever be registered when capacity=0
    assert er.status("u1") == UserStatus("waitlisted", 1)
    assert er.status("u2") == UserStatus("waitlisted", 2)
    assert er.snapshot()["registered"] == []

    # Cancel unknown should raise NotFound
    with pytest.raises(NotFound):
        er.cancel("missing")



#################################################################################
# Add your own additional tests here to cover more cases and edge cases as needed.
#################################################################################


def test_promoted_user_cancel_and_re_register():
    """
    EC2: User who was promoted from waitlist to registered cancels and tries to get back in.
    After promotion, cancel that user, then re-register. Should be treated as new.
    Validates C2, C3, C5; aligns with AC3, AC4, AC7.
    """
    er = EventRegistration(capacity=1)
    er.register("alice")          # registered
    er.register("bob")             # waitlist pos1
    er.register("carol")           # waitlist pos2

    er.cancel("alice")              # promotes bob to registered
    assert er.status("alice") == UserStatus("none")
    assert er.status("bob") == UserStatus("registered")
    assert er.status("carol") == UserStatus("waitlisted", 1)

    # Now bob cancels
    er.cancel("bob")
    assert er.status("bob") == UserStatus("none")
    # carol should be promoted to registered
    assert er.status("carol") == UserStatus("registered")
    assert er.snapshot()["registered"] == ["carol"]
    assert er.snapshot()["waitlist"] == []

    # Bob tries to re-register (event is full? No, capacity 1, carol registered, so full)
    # Waitlist empty, so bob goes to waitlist
    er.register("bob")
    assert er.status("bob") == UserStatus("waitlisted", 1)
    assert er.snapshot()["registered"] == ["carol"]
    assert er.snapshot()["waitlist"] == ["bob"]


def test_status_on_empty_system():
    """
    EC3: No users exist yet and someone checks their status.
    Should return UserStatus("none").
    Validates C2; aligns with AC8 (status query for non-existent).
    """
    er = EventRegistration(capacity=5)
    assert er.status("nonexistent") == UserStatus("none")
    # Also check that snapshot returns empty lists
    assert er.snapshot()["registered"] == []
    assert er.snapshot()["waitlist"] == []


def test_cancel_and_re_register_when_full():
    """
    EC4: User tries to register immediately after canceling when the event is still full.
    After a registered user cancels, a waitlist user is promoted, so event remains full.
    The canceled user re-registers and should go to waitlist.
    Validates C2, C4; aligns with AC2, AC4.
    """
    er = EventRegistration(capacity=2)
    er.register("u1")
    er.register("u2")
    er.register("u3")   # waitlist pos1
    er.register("u4")   # waitlist pos2

    # Cancel u1 -> promotes u3, so still full (u2, u3 registered)
    er.cancel("u1")
    assert er.status("u1") == UserStatus("none")
    assert er.snapshot()["registered"] == ["u2", "u3"]
    assert er.snapshot()["waitlist"] == ["u4"]

    # u1 tries to register again (event full) -> goes to waitlist at end
    er.register("u1")
    assert er.status("u1") == UserStatus("waitlisted", 2)  # behind u4
    assert er.snapshot()["waitlist"] == ["u4", "u1"]

    # Now cancel u2 -> promotes u4, waitlist becomes [u1]
    er.cancel("u2")
    assert er.snapshot()["registered"] == ["u3", "u4"]
    assert er.snapshot()["waitlist"] == ["u1"]


def test_multiple_cancellations_and_fifo_order_preserved():
    """
    Additional test: multiple cancellations in sequence, ensuring FIFO order and positions update correctly.
    Covers C3, C7; aligns with AC3, AC6.
    """
    er = EventRegistration(capacity=3)
    # registered: a, b, c
    er.register("a")
    er.register("b")
    er.register("c")
    # waitlist: d, e, f
    er.register("d")
    er.register("e")
    er.register("f")

    # Cancel a -> promotes d, registered: b,c,d, waitlist: e,f
    er.cancel("a")
    assert er.snapshot()["registered"] == ["b", "c", "d"]
    assert er.snapshot()["waitlist"] == ["e", "f"]
    assert er.status("d") == UserStatus("registered")
    assert er.status("e") == UserStatus("waitlisted", 1)
    assert er.status("f") == UserStatus("waitlisted", 2)

    # Cancel b -> promotes e, registered: c,d,e, waitlist: f
    er.cancel("b")
    assert er.snapshot()["registered"] == ["c", "d", "e"]
    assert er.snapshot()["waitlist"] == ["f"]
    assert er.status("e") == UserStatus("registered")
    assert er.status("f") == UserStatus("waitlisted", 1)

    # Cancel d (registered) -> promotes f, registered: c,e,f, waitlist empty
    er.cancel("d")
    assert er.snapshot()["registered"] == ["c", "e", "f"]
    assert er.snapshot()["waitlist"] == []
    assert er.status("f") == UserStatus("registered")


def test_register_after_cancel_when_space_available():
    """
    Additional test: user cancels, freeing a spot, and a new user registers directly (no waitlist).
    Validates C1, C3.
    """
    er = EventRegistration(capacity=2)
    er.register("u1")
    er.register("u2")
    er.register("u3")  # waitlist

    # Cancel u1 -> promotes u3, registered: u2, u3, waitlist empty
    er.cancel("u1")
    assert er.snapshot()["registered"] == ["u2", "u3"]
    assert er.snapshot()["waitlist"] == []

    # Now register u4 -> should go to waitlist? No, capacity is 2 and it's full (u2, u3). So waitlist.
    er.register("u4")
    assert er.snapshot()["registered"] == ["u2", "u3"]
    assert er.snapshot()["waitlist"] == ["u4"]

    # Cancel u2 -> promotes u4, registered: u3, u4, waitlist empty
    er.cancel("u2")
    assert er.snapshot()["registered"] == ["u3", "u4"]
    assert er.snapshot()["waitlist"] == []

    # Now register u5 (space available? Yes, capacity 2, currently u3, u4, so full. Actually wait, u3 and u4 are registered, so still full. My bad.)
    # Let's simplify: create fresh event with capacity 2, register u1, cancel u1, then register u2 directly.
    er2 = EventRegistration(capacity=2)
    er2.register("u1")
    er2.register("u2")  # waitlist? No, capacity 2 so u2 registers.
    # Wait, that's not right. Let's do:
    er3 = EventRegistration(capacity=2)
    er3.register("x")
    er3.register("y")  # now full
    er3.cancel("x")    # frees spot, but no waitlist, so registered becomes ["y"]
    # Now register z directly
    er3.register("z")
    assert er3.snapshot()["registered"] == ["y", "z"]
    assert er3.snapshot()["waitlist"] == []

    # Add these two new tests after the existing ones

def test_case_sensitivity_user_ids():
    """
    Test case sensitivity: are "john" and "John" treated as the same user?
    Requirement does not specify, so we assume case‑sensitive.
    This test asserts they are distinct (i.e., no DuplicateError).
    If the system were case‑insensitive, this test would fail.
    """
    er = EventRegistration(capacity=5)
    s1 = er.register("john")
    s2 = er.register("John")   # different case, should succeed
    assert s1 == UserStatus("registered")
    assert s2 == UserStatus("registered")  # if case‑insensitive, would raise DuplicateRequest
    assert er.status("john") == UserStatus("registered")
    assert er.status("John") == UserStatus("registered")
    assert len(er.snapshot()["registered"]) == 2
    assert "john" in er.snapshot()["registered"]
    assert "John" in er.snapshot()["registered"]


def test_cancel_waitlisted_when_capacity_zero():
    """
    Edge case: capacity = 0, users go to waitlist. Cancel a waitlisted user
    and verify positions update correctly.
    """
    er = EventRegistration(capacity=0)
    er.register("a")  # waitlist pos1
    er.register("b")  # waitlist pos2
    er.register("c")  # waitlist pos3

    assert er.snapshot()["waitlist"] == ["a", "b", "c"]

    # Cancel "b"
    er.cancel("b")
    assert er.status("b") == UserStatus("none")
    assert er.snapshot()["waitlist"] == ["a", "c"]
    assert er.status("a") == UserStatus("waitlisted", 1)
    assert er.status("c") == UserStatus("waitlisted", 2)

    # Cancel "a"
    er.cancel("a")
    assert er.snapshot()["waitlist"] == ["c"]
    assert er.status("c") == UserStatus("waitlisted", 1)

# ... (existing tests remain unchanged) ...

# ==================== NEW TESTS FOR PERSONA-BASED CONSTRAINTS ====================

def test_promotion_explanation():
    """Covers C2, AC2: Verify that cancel returns an explanation when a promotion occurs."""
    er = EventRegistration(capacity=1)
    er.register("alice")
    er.register("bob")  # waitlisted

    # Cancel alice, which should promote bob
    result = er.cancel("alice")
    assert result == "bob was promoted because alice cancelled"
    assert er.status("bob") == UserStatus("registered")
    assert er.status("alice") == UserStatus("none")


def test_deterministic_behavior():
    """Covers C3, AC8: Running the same sequence twice yields identical final state."""
    er1 = EventRegistration(capacity=2)
    er2 = EventRegistration(capacity=2)

    # Define a sequence of operations
    ops = [
        ("register", "u1"),
        ("register", "u2"),
        ("register", "u3"),
        ("cancel", "u1"),
        ("register", "u4"),
        ("cancel", "u2"),
    ]

    # Apply to er1
    for op, user in ops:
        if op == "register":
            er1.register(user)
        else:
            er1.cancel(user)

    # Apply same sequence to er2
    for op, user in ops:
        if op == "register":
            er2.register(user)
        else:
            er2.cancel(user)

    # Snapshots should be identical
    assert er1.snapshot() == er2.snapshot()


def test_waitlisted_cancel_before_promotion_edge():
    """Covers EC3, C5, C3, AC7: Waitlisted user cancels before promotion; positions update correctly."""
    er = EventRegistration(capacity=1)
    er.register("alice")
    er.register("bob")   # waitlist pos1
    er.register("carol") # waitlist pos2
    er.register("dave")  # waitlist pos3

    # Cancel bob (waitlisted)
    er.cancel("bob")
    assert er.status("bob") == UserStatus("none")
    # Waitlist should now be carol (pos1), dave (pos2)
    assert er.status("carol") == UserStatus("waitlisted", 1)
    assert er.status("dave") == UserStatus("waitlisted", 2)

    # Now alice cancels -> should promote carol
    er.cancel("alice")
    assert er.status("alice") == UserStatus("none")
    assert er.status("carol") == UserStatus("registered")
    assert er.status("dave") == UserStatus("waitlisted", 1)


def test_promoted_user_cancel_and_re_register_edge():
    """Covers EC2, C3, C5, AC3, AC7: Promoted user cancels and re-registers while full."""
    er = EventRegistration(capacity=1)
    er.register("alice")
    er.register("bob")   # waitlist
    er.register("carol") # waitlist

    # Cancel alice -> promotes bob
    er.cancel("alice")
    assert er.status("bob") == UserStatus("registered")
    assert er.status("carol") == UserStatus("waitlisted", 1)

    # Bob cancels -> promotes carol
    er.cancel("bob")
    assert er.status("bob") == UserStatus("none")
    assert er.status("carol") == UserStatus("registered")
    assert er.snapshot()["waitlist"] == []

    # Bob re-registers (event full because carol is registered) -> goes to waitlist
    er.register("bob")
    assert er.status("bob") == UserStatus("waitlisted", 1)
    assert er.snapshot()["registered"] == ["carol"]
    assert er.snapshot()["waitlist"] == ["bob"]


def test_no_unsolicited_notifications():
    """Covers C4, AC3: Methods do not print or send notifications; only return values."""
    import io
    import sys
    er = EventRegistration(capacity=2)
    er.register("alice")
    er.register("bob")
    er.register("carol")  # waitlist

    # Capture stdout/stderr
    captured_output = io.StringIO()
    sys.stdout = captured_output
    sys.stderr = captured_output

    # Perform operations that might produce output
    er.cancel("alice")   # should return explanation string, but not print
    er.status("bob")
    er.snapshot()

    # Restore stdout
    sys.stdout = sys.__stdout__
    sys.stderr = sys.__stderr__

    # No output should have been printed
    assert captured_output.getvalue() == ""