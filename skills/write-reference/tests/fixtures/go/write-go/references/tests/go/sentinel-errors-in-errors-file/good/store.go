package store

import "fmt"

type User struct {
	ID   int
	Name string
}

type Store struct {
	users map[int]User
}

// Find returns the user with the id, or an error when there is none.
func (s *Store) Find(id int) (User, error) {
	u, ok := s.users[id]
	if !ok {
		return User{}, fmt.Errorf("Find: %w", ErrNotFound)
	}
	return u, nil
}
