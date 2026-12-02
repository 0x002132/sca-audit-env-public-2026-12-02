package backend

import "database/sql"

type DepositRow struct {
	ID     int64
	Sender string
	Amount string
}

type IndexerService struct {
	db *sql.DB
}

func (s *IndexerService) FetchDeposits() ([]DepositRow, error) {
	rows, err := s.db.Query("SELECT id, sender, amount FROM deposits")
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	return nil, nil
}
