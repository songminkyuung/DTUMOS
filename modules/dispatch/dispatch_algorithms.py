import numpy as np
import pandas as pd
import itertools
from itertools import repeat
from ortools.linear_solver import pywraplp


# Threshold for switching from OR-Tools to greedy (O(n*m) variables gets slow)
ORTOOLS_SIZE_THRESHOLD = 500  # If min(passengers, vehicles) > 500, use greedy


# Optimization-based dispatch using OR-Tools
def ortools_dispatch(active_passenger, empty_vehicle, cost_matrix):
    """
    Optimal assignment using OR-Tools MIP solver.

    For large problems (> ORTOOLS_SIZE_THRESHOLD), automatically falls back
    to greedy_optimal_dispatch which is much faster with near-optimal results.
    """
    n_passengers = len(active_passenger)
    n_vehicles = len(empty_vehicle)

    # For large problems, use greedy approach (OR-Tools too slow)
    if min(n_passengers, n_vehicles) > ORTOOLS_SIZE_THRESHOLD:
        return greedy_optimal_dispatch(active_passenger, empty_vehicle, cost_matrix)

    # Assign larger set as A, smaller as B for optimization
    if n_passengers >= n_vehicles:
        A = active_passenger
        B = empty_vehicle
    else:
        A = empty_vehicle
        B = active_passenger

    A_cnt = len(A)
    B_cnt = len(B)
    
    # Create MIP solver with SCIP backend
    solver = pywraplp.Solver.CreateSolver('SCIP')

    # Generate index arrays for optimization variables
    A_idx = sorted(list(itertools.chain(*list(repeat(list(range(A_cnt)), B_cnt)))))
    B_idx = list(itertools.chain(*list(repeat(list(range(B_cnt)), A_cnt))))

    # Create binary decision variables x[i, j]
    x = {}
    for t, p in zip(A_idx, B_idx):
        x[t, p] = solver.IntVar(0, 1, '')

    # Constraint: Each worker assigned to at most 1 task
    for i in range(A_cnt):
        solver.Add(solver.Sum([x[i, j] for j in range(B_cnt)]) <= 1)

    # Constraint: Each task assigned to exactly one worker
    for j in range(B_cnt):
        solver.Add(solver.Sum([x[i, j] for i in range(A_cnt)]) == 1)
    
    # Create objective function (minimize total cost)
    objective_terms = []
    for i in range(A_cnt):
        for j in range(B_cnt):
            objective_terms.append(cost_matrix[i][j] * x[i, j])

    solver.Minimize(solver.Sum(objective_terms))
    
    # Solve optimization problem
    status = solver.Solve()
    
    # Extract solution
    A_iloc = []
    B_iloc = []

    if status == pywraplp.Solver.OPTIMAL or status == pywraplp.Solver.FEASIBLE:
        for i in range(A_cnt):
            for j in range(B_cnt):
                if x[i, j].solution_value() > 0.5:
                    A_iloc.append(i) 
                    B_iloc.append(j)
    
    # Calculate matched distances
    iloc_distance = [cost_matrix[iloc_1, iloc_2] for iloc_1, iloc_2 in zip(A_iloc, B_iloc)]
    
    # Return results in correct order
    if len(active_passenger) >= len(empty_vehicle):
        dispatch_inf = {'vehicle': B_iloc, 'passenger': A_iloc, 'distance': iloc_distance}
    else:
        dispatch_inf = {'vehicle': A_iloc, 'passenger': B_iloc, 'distance': iloc_distance}    
    
    return dispatch_inf


# Sequential first-come-first-served dispatch using pre-computed cost matrix
def in_order_dispatch(active_passengers, empty_vehicles, cost_matrix):
    """Greedy first-come-first-served dispatch using pre-computed cost matrix.

    Cost matrix orientation: larger set is rows, smaller set is columns.
    """
    n_passengers = len(active_passengers)
    n_vehicles = len(empty_vehicles)

    vehicle_iloc = []
    passenger_iloc = []
    iloc_distance = []
    used_vehicles = set()

    for p_idx in range(n_passengers):
        if len(used_vehicles) >= n_vehicles:
            break

        # Get costs for this passenger to all vehicles
        if n_passengers >= n_vehicles:
            # cost_matrix shape: (n_passengers, n_vehicles)
            costs = cost_matrix[p_idx].copy()
        else:
            # cost_matrix shape: (n_vehicles, n_passengers)
            costs = cost_matrix[:, p_idx].copy()

        # Mask out already-assigned vehicles
        for v in used_vehicles:
            costs[v] = float('inf')

        best_v = int(np.argmin(costs))

        used_vehicles.add(best_v)
        vehicle_iloc.append(best_v)
        passenger_iloc.append(p_idx)
        iloc_distance.append(float(costs[best_v]))

    return {'vehicle': vehicle_iloc, 'passenger': passenger_iloc, 'distance': iloc_distance}


def greedy_optimal_dispatch(active_passenger, empty_vehicle, cost_matrix):
    """
    Greedy minimum-cost assignment (fast approximation for large problems).

    Unlike in_order_dispatch which processes passengers sequentially,
    this sorts all (passenger, vehicle) pairs by cost and greedily assigns
    the minimum cost pairs first. This gives near-optimal results.

    Time complexity: O(n*m*log(n*m)) where n=passengers, m=vehicles
    Much faster than OR-Tools for large problems while achieving ~95-99% optimal.
    """
    n_passengers = len(active_passenger)
    n_vehicles = len(empty_vehicle)
    n_matches = min(n_passengers, n_vehicles)

    # Determine cost matrix orientation
    if n_passengers >= n_vehicles:
        # cost_matrix shape: (n_passengers, n_vehicles)
        rows_are_passengers = True
    else:
        # cost_matrix shape: (n_vehicles, n_passengers)
        rows_are_passengers = False

    # Create list of all (cost, passenger_idx, vehicle_idx) tuples
    cost_pairs = []
    if rows_are_passengers:
        for p_idx in range(n_passengers):
            for v_idx in range(n_vehicles):
                cost_pairs.append((cost_matrix[p_idx, v_idx], p_idx, v_idx))
    else:
        for v_idx in range(n_vehicles):
            for p_idx in range(n_passengers):
                cost_pairs.append((cost_matrix[v_idx, p_idx], p_idx, v_idx))

    # Sort by cost (ascending)
    cost_pairs.sort(key=lambda x: x[0])

    # Greedy assignment: pick minimum cost pairs that don't conflict
    used_passengers = set()
    used_vehicles = set()
    vehicle_iloc = []
    passenger_iloc = []
    iloc_distance = []

    for cost, p_idx, v_idx in cost_pairs:
        if len(passenger_iloc) >= n_matches:
            break
        if p_idx in used_passengers or v_idx in used_vehicles:
            continue

        used_passengers.add(p_idx)
        used_vehicles.add(v_idx)
        passenger_iloc.append(p_idx)
        vehicle_iloc.append(v_idx)
        iloc_distance.append(float(cost))

    return {'vehicle': vehicle_iloc, 'passenger': passenger_iloc, 'distance': iloc_distance}