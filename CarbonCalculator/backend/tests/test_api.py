TEST_USER = {
    "name": "Test User",
    "email": "testuser@example.com",
    "password": "CarbonSafePassword42!"
}

SAMPLE_PAYLOAD = {
    "travel": 5.0,
    "energy": 8.0,
    "food": 3.0
}


def test_register_login_and_endpoints(test_client, csrf_post):
    user = {
        "name": TEST_USER["name"],
        "email": TEST_USER["email"],
        "password": TEST_USER["password"],
    }

    # Register
    resp = csrf_post('/api/register', json=user)
    assert resp.status_code == 201
    data = resp.get_json()
    assert data.get('success') is True

    # Login
    resp = csrf_post('/api/login', json={
        "email": user["email"],
        "password": user["password"],
    })
    assert resp.status_code == 200
    login_data = resp.get_json()
    assert login_data.get('success') is True
    user = login_data.get('user')
    assert user and user.get('email') == TEST_USER['email']

    # Create a footprint calculation while logged in
    resp = csrf_post('/api/calculate', json=SAMPLE_PAYLOAD)
    assert resp.status_code == 200
    calc_data = resp.get_json()
    assert calc_data.get('success') is True
    assert 'footprint' in calc_data

    # History (should be scoped to this user)
    resp = test_client.get('/api/history')
    assert resp.status_code == 200
    history = resp.get_json()
    assert isinstance(history, list)
    assert len(history) == 1
    record = history[0]
    assert record.get('user_id') is not None
    assert record.get('total_footprint') is not None

    # Activities
    resp = test_client.get('/api/activities')
    assert resp.status_code == 200
    activities = resp.get_json()
    assert isinstance(activities, list)
    assert len(activities) >= 1

    # Recommendations
    resp = test_client.get('/api/recommendations')
    assert resp.status_code == 200
    recs = resp.get_json()
    assert isinstance(recs, list)

    # Stats
    resp = test_client.get('/api/stats')
    assert resp.status_code == 200
    stats = resp.get_json()
    assert 'current_score' in stats
    assert stats['unit'] == 't CO2e/year'
    assert stats['basis'] == 'legacy_annualized_estimate'
    assert stats['activity_emissions_available'] is False
    assert 'trees_saved' not in stats
    assert 'total_savings' not in stats


def test_unauthorized_access(test_client):
    # Each test receives a new client with an independent session.
    resp = test_client.get('/api/history')
    assert resp.status_code == 401
    resp = test_client.get('/api/activities')
    assert resp.status_code == 401
    resp = test_client.get('/api/recommendations')
    assert resp.status_code == 401
    resp = test_client.get('/api/stats')
    assert resp.status_code == 401
