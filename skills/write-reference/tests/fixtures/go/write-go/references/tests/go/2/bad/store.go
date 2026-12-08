package store

import "errors"

type User struct {
	ID   int
	Name string
}

type Store struct {
	users map[int]User
}

var ErrNotFound = errors.New("user not found")

// Find returns the user with the id, or an error when there is none.
func (s *Store) Find(id int) (User, error) {
	u, ok := s.users[id]
	if !ok {
		return User{}, ErrNotFound
	}
	return u, nil
}
