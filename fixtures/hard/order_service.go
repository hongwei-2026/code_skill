package orders

import "errors"

type Order struct {
	ID     string
	Amount float64
	Status string
}

func (o *Order) Validate() error {
	if o.ID == "" {
		return errors.New("id required")
	}
	if o.Amount < 0 {
		return errors.New("amount negative")
	}
	if o.Status != "pending" && o.Status != "paid" {
		return errors.New("invalid status")
	}
	return nil
}

func MergeOrders(a, b *Order) (*Order, error) {
	if a == nil || b == nil {
		return nil, errors.New("nil order")
	}
	return &Order{ID: a.ID + "+" + b.ID, Amount: a.Amount + b.Amount, Status: "pending"}, nil
}
